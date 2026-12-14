from datetime import datetime, timezone
import random
from app.extensions import db
from app.models.patient import Patient
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import VitalMeasurement, VitalSourceConstants, ConsciousnessConstants
from app.models.red_flag import RedFlag, CaseRedFlag
from app.services.audit_service import log_audit
from app.services.broadcast_service import broadcast_event

def generate_case_number():
    date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    random_suffix = random.randint(1000, 9999)
    case_number = f"CASO-{date_str}-{random_suffix}"
    while EmergencyCase.query.filter_by(case_number=case_number).first() is not None:
        random_suffix = random.randint(1000, 9999)
        case_number = f"CASO-{date_str}-{random_suffix}"
    return case_number

def register_patient(age, gender, national_id=None, first_name=None, last_name=None, is_anonymous=False,
                     soaps_code=None, sus_code=None, otb_origin=None, consultation_reason=None):
    if age < 18:
        raise ValueError("El prototipo está restringido exclusivamente a pacientes adultos (mayores o iguales a 18 años).")

    if is_anonymous:
        patient = Patient(
            national_id=None,
            first_name=None,
            last_name=None,
            age=age,
            gender=gender,
            is_anonymous=True,
            is_synthetic=True,
            soaps_code=None,
            sus_code="SUS-EMERGENCIA-LEY1152",
            otb_origin=otb_origin or "Distrito 3 - Desconocida",
            consultation_reason=consultation_reason or "Urgencia / Paciente no identificado"
        )
    else:
        auto_soaps = f"SOAPS-{datetime.now(timezone.utc).strftime('%Y')}-{random.randint(10000, 99999)}"
        patient = Patient(
            national_id=national_id.strip() if national_id else None,
            first_name=first_name.strip() if first_name else "Paciente",
            last_name=last_name.strip() if last_name else "",
            age=age,
            gender=gender,
            is_anonymous=False,
            is_synthetic=True,
            soaps_code=soaps_code.strip() if soaps_code else auto_soaps,
            sus_code=sus_code.strip() if sus_code else "SUS-HABILITADO-LEY1152",
            otb_origin=otb_origin.strip() if otb_origin else "Distrito 3 - Sarcobamba",
            consultation_reason=consultation_reason.strip() if consultation_reason else "Evaluacion de urgencia"
        )

    db.session.add(patient)
    db.session.commit()

    log_audit(
        action="patient_registered",
        entity_name="patient",
        entity_id=patient.id,
        new_values=patient.to_dict(),
        reason="Registro de paciente en admision"
    )
    return patient

def create_case_for_patient(patient_id):
    patient = db.session.get(Patient, patient_id)
    if not patient:
        raise ValueError("Paciente no encontrado.")

    case = EmergencyCase(
        patient_id=patient.id,
        case_number=generate_case_number(),
        status=CaseStatusConstants.WAITING_TRIAGE,
        is_synthetic=True
    )
    db.session.add(case)
    db.session.commit()

    log_audit(
        action="case_created",
        entity_name="emergency_case",
        entity_id=case.id,
        new_values=case.to_dict(),
        reason="Apertura de caso de emergencia en admision"
    )
    broadcast_event("case_admitted", case.to_dict())
    return case

def record_vitals(case_id, source=VitalSourceConstants.MANUAL, heart_rate=None, respiratory_rate=None,
                   spo2=None, systolic_bp=None, diastolic_bp=None, temperature=None,
                   consciousness=ConsciousnessConstants.ALERT, on_oxygen=False, signal_quality=None):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        raise ValueError("Caso no encontrado.")

    measurement = VitalMeasurement(
        case_id=case.id,
        source=source,
        heart_rate=float(heart_rate) if heart_rate is not None else None,
        respiratory_rate=float(respiratory_rate) if respiratory_rate is not None else None,
        spo2=float(spo2) if spo2 is not None else None,
        systolic_bp=float(systolic_bp) if systolic_bp is not None else None,
        diastolic_bp=float(diastolic_bp) if diastolic_bp is not None else None,
        temperature=float(temperature) if temperature is not None else None,
        consciousness=consciousness,
        on_oxygen=bool(on_oxygen),
        signal_quality=float(signal_quality) if signal_quality is not None else (1.0 if source == VitalSourceConstants.MANUAL else None),
        is_synthetic=True
    )
    db.session.add(measurement)
    db.session.commit()

    log_audit(
        action="vital_recorded",
        entity_name="vital_measurement",
        entity_id=measurement.id,
        new_values=measurement.to_dict(),
        reason=f"Registro de signos vitales (fuente: {source})"
    )
    from app.services.reassessment_service import check_deterioration_on_new_vitals
    check_deterioration_on_new_vitals(case.id, measurement)

    return measurement

def assign_case_red_flags(case_id, red_flag_ids):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        raise ValueError("Caso no encontrado.")

    CaseRedFlag.query.filter_by(case_id=case.id).delete()

    created_flags = []
    for rfid in red_flag_ids:
        flag = db.session.get(RedFlag, int(rfid))
        if flag and flag.is_active:
            crf = CaseRedFlag(case_id=case.id, red_flag_id=flag.id)
            db.session.add(crf)
            created_flags.append(flag.code)

    db.session.commit()

    log_audit(
        action="red_flags_assigned",
        entity_name="emergency_case",
        entity_id=case.id,
        new_values={"assigned_flags": created_flags},
        reason="Asignacion de banderas rojas clinicas al caso"
    )
    return created_flags
