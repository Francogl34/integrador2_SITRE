import unicodedata
from datetime import datetime, timezone
from app.extensions import db
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import VitalMeasurement
from app.models.triage_assessment import TriageAssessment
from app.models.assignment import Assignment
from app.models.resource_area import ResourceArea
from app.models.resource_status_history import CaseResourceAssignment
from app.models.user import User, RoleConstants
from app.services.audit_service import log_audit
from app.services.broadcast_service import broadcast_event


def _normalize_text(text):
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def determine_specialty_and_area(case, level=None, vitals=None, lesion_code=None):
    """Determina especialidad medica, medico especialista y area fisica exacta segun motivo, lesion y gravedad."""
    lvl = int(level) if level is not None else (case.current_level or 3)
    reason_norm = _normalize_text(case.patient.consultation_reason if case and case.patient else "")
    lesion_norm = _normalize_text(lesion_code)

    trauma_lesions = {
        "fractura_expuesta",
        "fractura_osea",
        "luxacion_dislocacion",
        "hematoma_contusion",
        "corte_profundo",
        "corte_superficial",
    }
    trauma_keywords = (
        "caida", "fractura", "luxacion", "dislocacion", "traumatismo", "trauma",
        "golpe", "esguince", "hematoma", "contusion", "accidente", "herida",
        "corte", "laceracion", "extremidad", "tobillo", "rodilla", "brazo",
        "pierna", "hombro", "craneo", "cabeza"
    )

    surgery_burn_lesions = {"quemadura_termica", "infeccion_purulenta"}
    surgery_burn_keywords = (
        "quemadura", "flictena", "escaldadura", "pus", "purulento",
        "infeccion cutanea", "absceso", "celulitis", "mordedura",
        "sutura", "quirurgic", "apendicitis", "abdomen agudo", "dolor abdominal agudo"
    )

    gineco_keywords = ("ginecolog", "obstetr", "embaraz", "gestant", "parto", "sangrado vaginal")

    cardio_keywords = (
        "cardio", "hipertens", "toracico", "infarto", "arritmia",
        "palpitacion", "shock", "paro", "convulsion", "coma", "desmayo", "sincope"
    )

    respiratory_keywords = ("respirat", "disnea", "neumonia", "asma", "bronco", "ira", "tos", "ahogo")

    # 1. Traumatologia y Ortopedia (caidas, fracturas, luxaciones, heridas traumaticas)
    if lesion_norm in trauma_lesions or any(k in reason_norm for k in trauma_keywords):
        specialty = "Traumatologia y Ortopedia"
        doctor_username = "doctor_trauma"
        if lvl == 1 or lesion_norm == "fractura_expuesta":
            area_code = "C-EMG-01"
            area_name = "Cubiculo 1 - Reanimacion y Trauma Grave (C-EMG-01)"
        elif lvl in (2, 3) or lesion_norm in ("fractura_osea", "luxacion_dislocacion", "corte_profundo"):
            area_code = "SP-02"
            area_name = "Sala de Traumatologia e Inmovilizacion (SP-02)"
        else:
            area_code = "SP-01"
            area_name = "Sala de Curaciones y Procedimientos Traumatologicos (SP-01)"
        return specialty, doctor_username, area_code, area_name

    # 2. Cirugia Menor, Quemados y Curaciones
    if lesion_norm in surgery_burn_lesions or any(k in reason_norm for k in surgery_burn_keywords):
        specialty = "Cirugia Menor, Quemados y Curaciones"
        doctor_username = "doctor_cirugia"
        if lvl in (1, 2):
            area_code = "C-EMG-02"
            area_name = "Cubiculo 2 - Procedimientos, Quemados y Suturas (C-EMG-02)"
        else:
            area_code = "SP-01"
            area_name = "Sala de Curaciones Esteriles y Quemados (SP-01)"
        return specialty, doctor_username, area_code, area_name

    # 3. Ginecologia y Obstetricia
    if any(k in reason_norm for k in gineco_keywords):
        return (
            "Ginecologia y Obstetricia",
            "doctor_gineco",
            "C-OBS-05",
            "Area de Urgencias Materno-Obstetricas (C-OBS-05)"
        )

    # 4. Emergenciologia y Cardiologia (criticos / crisis hipertensiva / shock)
    has_cardio_vitals = False
    if vitals:
        sbp = vitals.systolic_bp
        hr = vitals.heart_rate
        if (sbp is not None and (sbp >= 180 or sbp <= 85)) or (hr is not None and (hr >= 130 or hr <= 45)):
            has_cardio_vitals = True

    if lvl == 1 or has_cardio_vitals or any(k in reason_norm for k in cardio_keywords):
        specialty = "Emergenciologia y Cardiologia"
        doctor_username = "doctor_cardio"
        if lvl in (1, 2):
            area_code = "C-EMG-01"
            area_name = "Cubiculo 1 - Reanimacion y Monitoreo Cardiorrespiratorio (C-EMG-01)"
        else:
            area_code = "C-OBS-01"
            area_name = "Area de Monitoreo Cardiovascular / Observacion 01 (C-OBS-01)"
        return specialty, doctor_username, area_code, area_name

    # 5. Medicina Interna y Urgencias Generales (respiratorio, gastro, dermatologia leve, otros)
    specialty = "Medicina Interna y Urgencias Generales"
    doctor_username = "doctor1"
    needs_o2_area = any(k in reason_norm for k in respiratory_keywords)
    if vitals and ((vitals.spo2 is not None and vitals.spo2 < 94) or vitals.on_oxygen):
        needs_o2_area = True

    if needs_o2_area:
        area_code = "C-EMG-03"
        area_name = "Cubiculo 3 - Terapia Respiratoria, Oxigeno e Hidratacion (C-EMG-03)"
    elif lvl in (2, 3):
        area_code = "C-OBS-02"
        area_name = "Area de Observacion Clinica e Hidratacion (C-OBS-02)"
    else:
        area_code = "C-OBS-03"
        area_name = "Area de Atencion Clinica General / Observacion (C-OBS-03)"

    return specialty, doctor_username, area_code, area_name


def _resolve_specialist_doctor(preferred_username, specialty=None):
    def _active_load(user_obj):
        return Assignment.query.filter_by(doctor_id=user_obj.id, released_at=None).count()

    candidates = []
    if specialty:
        spec_norm = _normalize_text(specialty)
        all_docs = User.query.filter_by(role=RoleConstants.DOCTOR, is_active=True).all()
        candidates = [d for d in all_docs if spec_norm and spec_norm in _normalize_text(d.specialty or "")]

    if not candidates and preferred_username:
        pref = User.query.filter_by(username=preferred_username, is_active=True).first()
        if pref:
            candidates = [pref]

    if candidates:
        return min(candidates, key=lambda d: (_active_load(d), 0 if d.username == preferred_username else 1))

    all_active_docs = User.query.filter_by(role=RoleConstants.DOCTOR, is_active=True).all()
    if all_active_docs:
        return min(all_active_docs, key=lambda d: (_active_load(d), 0 if d.username == "doctor1" else 1))
    return None


def dispatch_case_to_specialist_and_area(case, level, user_id=None, lesion_code=None):
    """Asigna automaticamente especialidad, medico especialista y area fisica exacta a un caso."""
    latest_vitals = case.vitals.order_by(VitalMeasurement.measured_at.desc()).first()
    specialty, doc_username, area_code, area_name = determine_specialty_and_area(
        case=case,
        level=level,
        vitals=latest_vitals,
        lesion_code=lesion_code
    )

    area = ResourceArea.query.filter_by(code=area_code).first()
    resolved_area_name = f"{area.name_es} ({area.code})" if area else area_name

    case.assigned_specialty = specialty
    case.destination_area_code = area_code
    case.destination_area_name = resolved_area_name

    doctor = _resolve_specialist_doctor(doc_username, specialty=specialty)
    if doctor:
        active_assign = Assignment.query.filter_by(case_id=case.id, released_at=None).first()
        if not active_assign or active_assign.doctor_id != doctor.id:
            if active_assign:
                active_assign.released_at = datetime.now(timezone.utc)
            db.session.add(Assignment(
                case_id=case.id,
                doctor_id=doctor.id,
                is_synthetic=True
            ))

    if area:
        active_ra = CaseResourceAssignment.query.filter_by(case_id=case.id, ended_at=None).first()
        if not active_ra or active_ra.resource_area_id != area.id:
            if active_ra:
                active_ra.ended_at = datetime.now(timezone.utc)
            db.session.add(CaseResourceAssignment(
                case_id=case.id,
                resource_area_id=area.id,
                is_synthetic=True
            ))

    db.session.commit()

    return {
        "specialty": specialty,
        "doctor_id": doctor.id if doctor else None,
        "doctor_username": doctor.username if doctor else None,
        "doctor_name": doctor.full_name if doctor else "Medico de Guardia",
        "area_code": area_code,
        "area_name": resolved_area_name,
    }


def emit_specialist_dispatch_alert(case, final_level, routing, finding_title=None):
    """Crea o actualiza una alerta dirigida directamente al medico especialista asignado del area y la transmite en vivo."""
    from app.models.alert import Alert, AlertTypeConstants, AlertSeverityConstants
    from app.services.alert_service import create_alert

    if final_level == 1:
        sev = AlertSeverityConstants.CRITICAL
    elif final_level == 2:
        sev = AlertSeverityConstants.HIGH
    elif final_level == 3:
        sev = AlertSeverityConstants.MEDIUM
    else:
        sev = AlertSeverityConstants.LOW

    patient_label = case.patient.get_full_name() if case.patient else case.case_number
    detail_label = finding_title or (case.patient.consultation_reason if case.patient else "Evaluacion de urgencia")
    msg = (
        f"Nivel {final_level} ({str(detail_label)[:70]}) · "
        f"Paciente {patient_label} asignado a {routing['doctor_name']} "
        f"[{routing['specialty']} · Área {routing['area_code']}]"
    )[:250]

    existing_alert = Alert.query.filter_by(
        case_id=case.id,
        alert_type=AlertTypeConstants.SPECIALIST_DISPATCH,
        is_resolved=False
    ).first()

    if existing_alert:
        existing_alert.severity = sev
        existing_alert.message_es = msg
        existing_alert.target_doctor_id = routing.get("doctor_id")
        existing_alert.created_at = datetime.now(timezone.utc)
        db.session.commit()
        dispatched_alert = existing_alert
        broadcast_event("new_alert", existing_alert.to_dict())
    else:
        dispatched_alert = create_alert(
            alert_type=AlertTypeConstants.SPECIALIST_DISPATCH,
            message_es=msg,
            case_id=case.id,
            severity=sev,
            target_doctor_id=routing.get("doctor_id")
        )

    broadcast_event("specialist_alert", {
        "alert": dispatched_alert.to_dict(),
        "case_id": case.id,
        "case_number": case.case_number,
        "patient_name": patient_label,
        "final_level": final_level,
        "triage_label_es": case.triage_label_es,
        "finding_title": detail_label,
        "routing": routing
    })
    return dispatched_alert


def auto_classify_and_dispatch_case(
    case_id,
    user_id=None,
    lesion_code=None,
    trigger_source="auto",
    finding_title=None,
    notify_doctor=True
):
    """Clasifica directamente el nivel de urgencia, asigna especialista disponible y emite alerta inmediata."""
    from app.services.triage_engine import compute_triage_suggestion
    from app.services.reassessment_service import schedule_case_reassessment
    from app.services.lesion_vision_engine import LESION_CLASSES
    from app.models.alert import Alert, AlertTypeConstants, AlertSeverityConstants
    from app.models.red_flag import RedFlag, CaseRedFlag
    from app.services.alert_service import create_alert

    case = db.session.get(EmergencyCase, case_id)
    if not case:
        raise ValueError("Caso no encontrado.")

    if lesion_code == "fractura_expuesta":
        rf = RedFlag.query.filter_by(code="MASSIVE_HEMORRHAGE").first()
        if rf and not CaseRedFlag.query.filter_by(case_id=case.id, red_flag_id=rf.id).first():
            db.session.add(CaseRedFlag(case_id=case.id, red_flag_id=rf.id))
            db.session.commit()

    latest_vitals = case.vitals.order_by(VitalMeasurement.measured_at.desc()).first()
    has_flags = case.case_red_flags.count() > 0
    suggestion = compute_triage_suggestion(case.id)

    if lesion_code and lesion_code in LESION_CLASSES:
        lesion_lvl = int(LESION_CLASSES[lesion_code]["suggested_triage_level"])
        if latest_vitals is not None or has_flags:
            final_level = min(int(suggestion["suggested_level"]), lesion_lvl)
        else:
            final_level = lesion_lvl
        if not finding_title:
            finding_title = LESION_CLASSES[lesion_code]["title_es"]
    else:
        final_level = int(suggestion["suggested_level"])

    case.current_level = final_level
    if case.status == CaseStatusConstants.WAITING_TRIAGE:
        case.status = CaseStatusConstants.TRIAGED
    case.triaged_at = datetime.now(timezone.utc)

    assessment = TriageAssessment(
        case_id=case.id,
        rules_level=suggestion["rules_level"],
        news2_score=suggestion["news2_score"],
        news2_level=suggestion["news2_level"],
        ml_level=suggestion["safe_ml_level"],
        suggested_level=final_level,
        final_level=final_level,
        overridden_by=None,
        override_reason=None,
        ml_model_version=suggestion["ml_version"],
        is_synthetic=True
    )
    db.session.add(assessment)
    db.session.commit()

    routing = dispatch_case_to_specialist_and_area(
        case=case,
        level=final_level,
        user_id=user_id,
        lesion_code=lesion_code
    )

    schedule_case_reassessment(case.id, final_level)

    dispatched_alert = None
    if notify_doctor:
        dispatched_alert = emit_specialist_dispatch_alert(
            case=case,
            final_level=final_level,
            routing=routing,
            finding_title=finding_title
        )

    log_audit(
        action="triage_auto_classified_and_dispatched",
        entity_name="emergency_case",
        entity_id=case.id,
        new_values={
            "final_level": final_level,
            "trigger_source": trigger_source,
            "lesion_code": lesion_code,
            **routing
        },
        reason=f"Clasificacion directa Nivel {final_level} y alerta a {routing['doctor_name']} ({routing['specialty']} - {routing['area_code']})",
        user_id=user_id
    )

    broadcast_event("case_triaged", {
        "case_id": case.id,
        "case_number": case.case_number,
        "final_level": final_level,
        "routing": routing,
        "assessment": assessment.to_dict()
    })

    return {
        "final_level": final_level,
        "triage_label_es": case.triage_label_es,
        "assessment": assessment.to_dict(),
        "routing": routing,
        "alert": dispatched_alert.to_dict() if dispatched_alert else None
    }
