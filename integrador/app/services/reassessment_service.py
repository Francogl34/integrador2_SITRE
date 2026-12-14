from datetime import datetime, timezone, timedelta
from app.extensions import db
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import VitalMeasurement
from app.models.triage_assessment import TriageAssessment
from app.models.reassessment_schedule import ReassessmentSchedule, ReassessmentStatusConstants
from app.models.alert import Alert, AlertTypeConstants, AlertSeverityConstants
from app.services.news2_calculator import calculate_news2, get_threshold_value
from app.services.triage_engine import compute_triage_suggestion, get_target_time_minutes
from app.services.alert_service import create_alert
from app.services.broadcast_service import broadcast_event
from app.services.audit_service import log_audit

REASSESSMENT_INTERVAL_KEYS = {
    1: 5.0,
    2: "reassessment_interval_level_2_minutes",
    3: "reassessment_interval_level_3_minutes",
    4: "reassessment_interval_level_4_minutes",
    5: "reassessment_interval_level_5_minutes"
}

DEFAULT_REASSESSMENT_INTERVALS = {
    1: 5.0,
    2: 15.0,
    3: 30.0,
    4: 60.0,
    5: 120.0
}

def get_reassessment_interval_minutes(level):
    key = REASSESSMENT_INTERVAL_KEYS.get(level)
    default = DEFAULT_REASSESSMENT_INTERVALS.get(level, 30.0)
    if isinstance(key, str):
        return int(get_threshold_value(key, default))
    return int(default)

def schedule_case_reassessment(case_id, level):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        raise ValueError("Caso no encontrado.")

    interval = get_reassessment_interval_minutes(level)
    now_utc = datetime.now(timezone.utc)
    scheduled_for = now_utc + timedelta(minutes=interval)

    ReassessmentSchedule.query.filter_by(case_id=case.id, status=ReassessmentStatusConstants.PENDING).update(
        {"status": ReassessmentStatusConstants.CANCELLED}
    )

    schedule = ReassessmentSchedule(
        case_id=case.id,
        scheduled_for=scheduled_for,
        target_interval_minutes=interval,
        status=ReassessmentStatusConstants.PENDING,
        is_synthetic=True
    )
    db.session.add(schedule)
    db.session.commit()

    return schedule

def check_deterioration_on_new_vitals(case_id, new_vital):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        return None

    last_assessment = case.triage_assessments.order_by(TriageAssessment.created_at.desc()).first()
    prev_level = case.current_level or 5
    prev_score = last_assessment.news2_score if last_assessment else 0

    new_news2 = calculate_news2(
        heart_rate=new_vital.heart_rate,
        respiratory_rate=new_vital.respiratory_rate,
        spo2=new_vital.spo2,
        systolic_bp=new_vital.systolic_bp,
        temperature=new_vital.temperature,
        consciousness=new_vital.consciousness,
        on_oxygen=new_vital.on_oxygen
    )

    new_score = new_news2["total_score"]
    suggestion = compute_triage_suggestion(case.id)
    new_suggested_level = suggestion["suggested_level"]

    is_score_deteriorated = (new_score - prev_score) >= 2
    is_level_escalated = (new_suggested_level < prev_level)

    triggered_alert = None
    if is_score_deteriorated or is_level_escalated:
        msg = (
            f"Deterioro clinico en paciente {case.patient.get_full_name()}: "
            f"NEWS2 subio de {prev_score} a {new_score} pts. "
            f"Nivel sugerido pasa a Nivel {new_suggested_level}."
        )
        triggered_alert = create_alert(
            alert_type=AlertTypeConstants.DETERIORATION,
            severity=AlertSeverityConstants.CRITICAL,
            message_es=msg,
            case_id=case.id
        )

        if is_level_escalated:
            case.current_level = new_suggested_level
            db.session.commit()
            log_audit(
                action="level_auto_escalated",
                entity_name="emergency_case",
                entity_id=case.id,
                new_values={"previous_level": prev_level, "new_level": new_suggested_level},
                reason="Elevacion automatica de urgencia por deterioro de signos vitales"
            )

        broadcast_event("vital_deterioration", {
            "case_id": case.id,
            "case_number": case.case_number,
            "alert": triggered_alert.to_dict(),
            "new_level": case.current_level,
            "new_score": new_score
        })

    return triggered_alert

def check_overdue_waits_and_schedules():
    now_utc = datetime.now(timezone.utc)
    active_cases = EmergencyCase.query.filter(
        EmergencyCase.status.in_([CaseStatusConstants.WAITING_TRIAGE, CaseStatusConstants.TRIAGED])
    ).all()

    for case in active_cases:
        level = case.current_level or 5
        target = get_target_time_minutes(level)
        elapsed = (now_utc - case.arrived_at.replace(tzinfo=timezone.utc)).total_seconds() / 60.0

        if elapsed > target:
            existing = Alert.query.filter_by(
                case_id=case.id,
                alert_type=AlertTypeConstants.WAIT_EXCEEDED,
                is_resolved=False
            ).first()

            if not existing:
                create_alert(
                    alert_type=AlertTypeConstants.WAIT_EXCEEDED,
                    severity=AlertSeverityConstants.HIGH,
                    message_es=f"Tiempo objetivo ({target} min) excedido para caso {case.case_number}. Espera actual: {int(elapsed)} min.",
                    case_id=case.id
                )

