from datetime import datetime, timezone
from app.extensions import db
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import VitalMeasurement
from app.models.triage_assessment import TriageAssessment
from app.models.config_threshold import ConfigThreshold
from app.services.news2_calculator import calculate_news2, get_threshold_value
from app.services.ml_triage_model import predict_ml_triage_level
from app.services.audit_service import log_audit
from app.services.broadcast_service import broadcast_event

TARGET_TIME_KEYS = {
    1: "target_time_level_1_minutes",
    2: "target_time_level_2_minutes",
    3: "target_time_level_3_minutes",
    4: "target_time_level_4_minutes",
    5: "target_time_level_5_minutes"
}

DEFAULT_TARGET_TIMES = {
    1: 0,
    2: 10,
    3: 60,
    4: 120,
    5: 240
}

def get_target_time_minutes(level):
    key = TARGET_TIME_KEYS.get(level)
    default = DEFAULT_TARGET_TIMES.get(level, 60)
    return int(get_threshold_value(key, default))

def evaluate_layer1_rules(case, vitals):
    active_flags = case.case_red_flags.all()
    if active_flags:
        flag_codes = [f.red_flag.code for f in active_flags if f.red_flag]
        return 1, f"Banderas rojas presentes: {', '.join(flag_codes)}"

    if not vitals:
        return 5, "Sin signos vitales registrados"

    hr_low = get_threshold_value("extreme_hr_low", 40.0)
    hr_high = get_threshold_value("extreme_hr_high", 140.0)
    spo2_low = get_threshold_value("extreme_spo2_low", 85.0)
    sbp_low = get_threshold_value("extreme_sbp_low", 80.0)

    reasons = []
    if vitals.heart_rate is not None:
        if vitals.heart_rate <= hr_low:
            reasons.append(f"Bradicardia extrema ({vitals.heart_rate} <= {hr_low} lpm)")
        elif vitals.heart_rate >= hr_high:
            reasons.append(f"Taquicardia extrema ({vitals.heart_rate} >= {hr_high} lpm)")

    if vitals.spo2 is not None and vitals.spo2 <= spo2_low:
        reasons.append(f"Hipoxemia critica (SpO2 {vitals.spo2}% <= {spo2_low}%)")

    if vitals.systolic_bp is not None and vitals.systolic_bp <= sbp_low:
        reasons.append(f"Hipotension severa / shock (PAS {vitals.systolic_bp} <= {sbp_low} mmHg)")

    if vitals.consciousness in ["unresponsive", "pain"]:
        reasons.append(f"Estado de conciencia critico ({vitals.consciousness})")

    if reasons:
        return 1, "; ".join(reasons)

    return 5, "Sin criterios de riesgo vital inmediato"

def compute_triage_suggestion(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        raise ValueError("Caso no encontrado.")

    latest_vitals = case.vitals.order_by(VitalMeasurement.measured_at.desc()).first()
    has_flags = case.case_red_flags.count() > 0

    rules_level, rules_reason = evaluate_layer1_rules(case, latest_vitals)

    if latest_vitals:
        news2_res = calculate_news2(
            heart_rate=latest_vitals.heart_rate,
            respiratory_rate=latest_vitals.respiratory_rate,
            spo2=latest_vitals.spo2,
            systolic_bp=latest_vitals.systolic_bp,
            temperature=latest_vitals.temperature,
            consciousness=latest_vitals.consciousness,
            on_oxygen=latest_vitals.on_oxygen
        )
        news2_score = news2_res["total_score"]
        news2_level = news2_res["news2_level"]
        news2_breakdown = news2_res["breakdown"]
    else:
        news2_score = 0
        news2_level = 5
        news2_breakdown = {}

    age = case.patient.age if case.patient else 35
    ml_raw_level, ml_version = predict_ml_triage_level(
        age=age,
        heart_rate=latest_vitals.heart_rate if latest_vitals else 80,
        respiratory_rate=latest_vitals.respiratory_rate if latest_vitals else 16,
        spo2=latest_vitals.spo2 if latest_vitals else 98,
        systolic_bp=latest_vitals.systolic_bp if latest_vitals else 120,
        diastolic_bp=latest_vitals.diastolic_bp if latest_vitals else 80,
        temperature=latest_vitals.temperature if latest_vitals else 36.8,
        consciousness=latest_vitals.consciousness if latest_vitals else "alert",
        on_oxygen=latest_vitals.on_oxygen if latest_vitals else False,
        has_red_flags=has_flags
    )

    clinical_baseline = min(rules_level, news2_level)
    safe_ml_level = min(clinical_baseline, ml_raw_level)

    suggested_level = min(rules_level, news2_level, safe_ml_level)

    from app.services.resource_service import check_critical_resource_availability
    resource_check = check_critical_resource_availability(suggested_level, case.id)

    return {
        "case_id": case.id,
        "case_number": case.case_number,
        "rules_level": rules_level,
        "rules_reason": rules_reason,
        "news2_score": news2_score,
        "news2_level": news2_level,
        "news2_breakdown": news2_breakdown,
        "ml_raw_level": ml_raw_level,
        "safe_ml_level": safe_ml_level,
        "ml_version": ml_version,
        "suggested_level": suggested_level,
        "target_time_minutes": get_target_time_minutes(suggested_level),
        "resource_check": resource_check
    }

def confirm_triage_assessment(case_id, final_level, user_id=None, override_reason=None):
    suggestion = compute_triage_suggestion(case_id)
    suggested_level = suggestion["suggested_level"]

    final_level = int(final_level)
    if final_level < 1 or final_level > 5:
        raise ValueError("El nivel de triaje debe estar comprendido entre 1 y 5.")

    is_overridden = (final_level != suggested_level)
    if is_overridden and (not override_reason or not override_reason.strip()):
        raise ValueError("Es obligatorio ingresar un motivo clinico justificado para corregir el nivel sugerido por el sistema.")

    case = db.session.get(EmergencyCase, case_id)
    case.current_level = final_level
    case.status = CaseStatusConstants.TRIAGED
    case.triaged_at = datetime.now(timezone.utc)

    assessment = TriageAssessment(
        case_id=case.id,
        rules_level=suggestion["rules_level"],
        news2_score=suggestion["news2_score"],
        news2_level=suggestion["news2_level"],
        ml_level=suggestion["safe_ml_level"],
        suggested_level=suggested_level,
        final_level=final_level,
        overridden_by=user_id if is_overridden else None,
        override_reason=override_reason.strip() if is_overridden else None,
        ml_model_version=suggestion["ml_version"],
        is_synthetic=True
    )
    db.session.add(assessment)
    db.session.commit()

    log_audit(
        action="triage_confirmed" if not is_overridden else "triage_overridden",
        entity_name="triage_assessment",
        entity_id=assessment.id,
        new_values=assessment.to_dict(),
        reason=override_reason if is_overridden else "Confirmacion de nivel de triaje sugerido por el sistema",
        user_id=user_id
    )

    from app.services.reassessment_service import schedule_case_reassessment
    from app.services.specialty_routing_service import dispatch_case_to_specialist_and_area, emit_specialist_dispatch_alert
    routing = dispatch_case_to_specialist_and_area(case=case, level=final_level, user_id=user_id)
    schedule_case_reassessment(case.id, final_level)
    emit_specialist_dispatch_alert(case=case, final_level=final_level, routing=routing)

    broadcast_event("case_triaged", {
        "case_id": case.id,
        "case_number": case.case_number,
        "final_level": final_level,
        "routing": routing,
        "assessment": assessment.to_dict()
    })

    return assessment
