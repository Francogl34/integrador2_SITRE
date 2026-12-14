import os
import random
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.extensions import db
from app.models.alert import Alert, AlertSeverityConstants, AlertTypeConstants
from app.models.assignment import Assignment
from app.models.emergency_case import CaseStatusConstants, EmergencyCase
from app.models.patient import Patient
from app.models.reassessment_schedule import ReassessmentSchedule, ReassessmentStatusConstants
from app.models.red_flag import CaseRedFlag, RedFlag
from app.models.triage_assessment import TriageAssessment
from app.models.user import RoleConstants, User
from app.models.vital_measurement import ConsciousnessConstants, VitalMeasurement, VitalSourceConstants
from app.services.audit_service import log_audit
from scripts.seed_database import seed_red_flags, seed_resources, seed_thresholds, seed_users

FIRST_NAMES_M = [
    "Carlos", "Juan", "Mario", "Pedro", "Jorge", "Luis", "Ramiro", "Santos",
    "Zenon", "David", "Marco", "Rodrigo", "Diego", "Fernando", "Mateo", "Miguel",
    "Roberto", "Alvaro", "Erick", "Hugo"
]
FIRST_NAMES_F = [
    "Maria", "Juana", "Elena", "Rosa", "Clara", "Beatriz", "Gabriela", "Ana",
    "Lucia", "Patricia", "Carmen", "Martha", "Valeria", "Sofia", "Veronica",
    "Daniela", "Paola", "Carla", "Andrea", "Natalia"
]
LAST_NAMES = [
    "Mamani", "Quispe", "Flores", "Condori", "Choque", "Vargas", "Rojas",
    "Gutierrez", "Lopez", "Mendoza", "Torrez", "Camacho", "Villarroel",
    "Rocha", "Alvarez", "Cruz", "Morales", "Pinto", "Salazar", "Arce"
]
OTB_POOL = [
    "OTB Sarcobamba", "OTB Condebamba", "OTB Villa Busch", "OTB Sarco Central",
    "OTB Queru Queru", "OTB Temporal", "OTB Mayorazgo", "OTB Cala Cala",
    "OTB Cona Cona", "OTB Tupuraya"
]

REASONS_BY_LEVEL = {
    1: [
        "Trauma grave / Fractura expuesta con hemorragia activa",
        "Dolor toracico opresivo intenso con diaforesis e hipotension",
        "Insuficiencia respiratoria aguda severa (SpO2 < 85%)",
        "Traumatismo craneoencefalico severo con alteracion de conciencia",
        "Status convulsivo / Shock hipovolemico"
    ],
    2: [
        "Corte profundo / Laceracion con sangrado activo para sutura",
        "Sospecha de luxacion / dislocacion articular aguda",
        "Fractura cerrada de extremidad con deformidad y dolor severo",
        "Crisis hipertensiva sintomatica (PA > 190/110 mmHg)",
        "Infeccion respiratoria aguda grave / Broncoespasmo moderado-severo"
    ],
    3: [
        "Herida infectada con exudado purulento y celulitis perilesional",
        "Quemadura termica de 2do grado con flictenas en extremidad",
        "Inflamacion / edema periarticular agudo post-traumatismo",
        "Mordedura canina en pierna (curacion y profilaxis antirrabica)",
        "Gastroenteritis aguda con deshidratacion moderada",
        "Dolor abdominal agudo en evaluacion"
    ],
    4: [
        "Corte o herida superficial (< 3 mm) para antisepsia y curacion",
        "Hematoma / contusion cerrada post-caida leve",
        "Irritacion cutanea / dermatitis alergica aguda",
        "Infeccion respiratoria aguda leve / faringoamigdalitis",
        "Esguince leve de tobillo"
    ],
    5: [
        "Control de herida en evolucion / retiro de puntos",
        "Lumbalgia cronica reagudizada sin signos de alarma",
        "Control de presion arterial ambulatoria",
        "Dermatitis leve localizada sin compromiso sistemico"
    ]
}

OVERRIDE_REASONS = [
    "Paciente refiere dolor toracico opresivo progresivo con antecedentes cardiacos.",
    "Empeoramiento clinico visible durante observacion en sala de espera.",
    "Adulto mayor fragil con riesgo de descompensacion rapida pese a signos basales.",
    "Antecedente de trauma craneal reciente con cefalea intensa y nauseas.",
    "Sangrado activo persistente tras compresion inicial; requiere sutura prioritaria."
]


def _unique_case_number(existing_numbers, day_dt, rng):
    date_str = day_dt.strftime("%Y%m%d")
    while True:
        cn = f"CASO-{date_str}-{rng.randint(1000, 9999)}"
        if cn not in existing_numbers:
            existing_numbers.add(cn)
            return cn


def _vitals_for_level(lvl, rng):
    if lvl == 1:
        hr = int(rng.choice([rng.integers(32, 41), rng.integers(138, 165)]))
        rr = int(rng.choice([rng.integers(6, 9), rng.integers(30, 40)]))
        spo2 = int(rng.integers(74, 87))
        sbp = int(rng.choice([rng.integers(68, 84), rng.integers(220, 242)]))
        dbp = int(sbp * rng.uniform(0.55, 0.65))
        temp = round(float(rng.choice([rng.uniform(33.8, 35.0), rng.uniform(39.2, 40.5)])), 1)
        cons = str(rng.choice([ConsciousnessConstants.CONFUSION, ConsciousnessConstants.PAIN, ConsciousnessConstants.UNRESPONSIVE]))
        on_oxy = True
        news2 = int(rng.integers(8, 13))
    elif lvl == 2:
        hr = int(rng.choice([rng.integers(42, 50), rng.integers(114, 134)]))
        rr = int(rng.choice([rng.integers(9, 12), rng.integers(22, 27)]))
        spo2 = int(rng.integers(89, 94))
        sbp = int(rng.choice([rng.integers(88, 100), rng.integers(182, 214)]))
        dbp = int(sbp * rng.uniform(0.58, 0.72))
        temp = round(float(rng.choice([rng.uniform(35.2, 35.9), rng.uniform(38.3, 39.1)])), 1)
        cons = str(rng.choice([ConsciousnessConstants.ALERT, ConsciousnessConstants.ALERT, ConsciousnessConstants.CONFUSION]))
        on_oxy = bool(rng.random() < 0.45)
        news2 = int(rng.integers(5, 8))
    elif lvl == 3:
        hr = int(rng.integers(92, 110))
        rr = int(rng.integers(18, 22))
        spo2 = int(rng.integers(94, 96))
        sbp = int(rng.integers(104, 142))
        dbp = int(sbp * rng.uniform(0.62, 0.76))
        temp = round(float(rng.uniform(37.4, 38.4)), 1)
        cons = ConsciousnessConstants.ALERT
        on_oxy = bool(rng.random() < 0.15)
        news2 = int(rng.integers(3, 5))
    elif lvl == 4:
        hr = int(rng.integers(64, 90))
        rr = int(rng.integers(14, 19))
        spo2 = int(rng.integers(96, 99))
        sbp = int(rng.integers(112, 134))
        dbp = int(sbp * rng.uniform(0.64, 0.76))
        temp = round(float(rng.uniform(36.5, 37.5)), 1)
        cons = ConsciousnessConstants.ALERT
        on_oxy = False
        news2 = int(rng.integers(1, 3))
    else:
        hr = int(rng.integers(66, 80))
        rr = int(rng.integers(14, 17))
        spo2 = int(rng.integers(97, 100))
        sbp = int(rng.integers(114, 128))
        dbp = int(sbp * rng.uniform(0.64, 0.74))
        temp = round(float(rng.uniform(36.3, 37.1)), 1)
        cons = ConsciousnessConstants.ALERT
        on_oxy = False
        news2 = 0
    return hr, rr, spo2, sbp, dbp, temp, cons, on_oxy, news2


def populate_rich_database(target_total_cases=220, seed=2026):
    rng = random.Random(seed)
    np_rng = __import__("numpy").random.default_rng(seed)

    app = create_app()
    with app.app_context():
        db.create_all()
        seed_thresholds()
        seed_users()
        seed_red_flags()
        seed_resources()

        nurse = User.query.filter_by(role=RoleConstants.NURSE).first()
        doctor = User.query.filter_by(role=RoleConstants.DOCTOR).first()
        red_flags = RedFlag.query.filter_by(is_active=True).all()

        existing_cases = EmergencyCase.query.count()
        existing_numbers = {c.case_number for c in EmergencyCase.query.with_entities(EmergencyCase.case_number).all()}
        to_create = max(0, target_total_cases - existing_cases)

        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)

        # Planificar cuotas de estados activos para que tableros y paneles se vean completos
        active_plan = (
            [CaseStatusConstants.WAITING_TRIAGE] * 8
            + [CaseStatusConstants.TRIAGED] * 16
            + [CaseStatusConstants.IN_CARE] * 6
            + [CaseStatusConstants.OBSERVATION] * 4
        )
        historical_statuses = (
            [CaseStatusConstants.DISCHARGED] * 13
            + [CaseStatusConstants.ADMITTED] * 3
            + [CaseStatusConstants.REFERRED] * 4
        )

        # Distribucion realista de niveles Manchester
        levels_pool = (
            [1] * max(1, int(to_create * 0.08))
            + [2] * max(1, int(to_create * 0.18))
            + [3] * max(1, int(to_create * 0.34))
            + [4] * max(1, int(to_create * 0.28))
            + [5] * max(1, int(to_create * 0.12))
        )
        while len(levels_pool) < to_create:
            levels_pool.append(3)
        rng.shuffle(levels_pool)

        created_cases = []
        triaged_active_cases = []
        in_care_cases = []
        level1_cases = []

        for idx in range(to_create):
            status = active_plan[idx] if idx < len(active_plan) else rng.choice(historical_statuses)
            lvl = None if status == CaseStatusConstants.WAITING_TRIAGE else levels_pool[idx]
            reason_lvl = lvl if lvl is not None else rng.choice([2, 3, 4])

            is_anon = rng.random() < 0.08
            gender = rng.choice(["Masculino", "Femenino"])
            age = rng.randint(18, 88)
            reason = rng.choice(REASONS_BY_LEVEL[reason_lvl])

            if is_anon:
                patient = Patient(
                    age=age,
                    gender=gender,
                    is_anonymous=True,
                    is_synthetic=True,
                    sus_code="SUS-EMERGENCIA-LEY1152",
                    otb_origin="Distrito 3 - Desconocida",
                    consultation_reason=f"Urgencia NN - {reason}"
                )
            else:
                fn = rng.choice(FIRST_NAMES_M if gender == "Masculino" else FIRST_NAMES_F)
                ln1 = rng.choice(LAST_NAMES)
                ln2 = rng.choice(LAST_NAMES)
                ci = f"{rng.randint(2100000, 9899999)} CB"
                patient = Patient(
                    national_id=ci,
                    first_name=fn,
                    last_name=f"{ln1} {ln2}",
                    age=age,
                    gender=gender,
                    is_anonymous=False,
                    is_synthetic=True,
                    soaps_code=f"SOAPS-2026-{rng.randint(10000, 99999)}",
                    sus_code=f"SUS-CBBA-{rng.randint(100000, 999999)}",
                    otb_origin=rng.choice(OTB_POOL),
                    consultation_reason=reason
                )
            db.session.add(patient)
            db.session.flush()

            if status == CaseStatusConstants.WAITING_TRIAGE:
                arrived_at = now_utc - timedelta(minutes=rng.randint(2, 22))
                triaged_at = None
                attended_at = None
                closed_at = None
            elif status in (CaseStatusConstants.TRIAGED, CaseStatusConstants.IN_CARE, CaseStatusConstants.OBSERVATION):
                arrived_at = now_utc - timedelta(minutes=rng.randint(12, 110))
                triaged_at = arrived_at + timedelta(minutes=rng.randint(2, 12))
                attended_at = (triaged_at + timedelta(minutes=rng.randint(4, 25))) if status != CaseStatusConstants.TRIAGED else None
                closed_at = None
            else:
                # Casos cerrados en los ultimos 14 dias
                arrived_at = now_utc - timedelta(hours=rng.randint(3, 320))
                triaged_at = arrived_at + timedelta(minutes=rng.randint(2, 15))
                attended_at = triaged_at + timedelta(minutes=rng.randint(4, 38))
                closed_at = attended_at + timedelta(minutes=rng.randint(25, 180))

            referral_dest = None
            referral_reason = None
            closure_reason = None
            if status == CaseStatusConstants.REFERRED:
                if lvl == 1 or rng.random() < 0.45:
                    referral_dest = "Complejo Hospitalario Viedma (3er Nivel)"
                    referral_reason = "Requiere resolucion de alta complejidad / UTI / Traumatologia 3er nivel (Ley 1152)"
                else:
                    referral_dest = "Hospital del Norte (2do Nivel)"
                    referral_reason = "Requiere valoracion especializada / cirugia / RX fuera de horario"
                closure_reason = f"Derivado a {referral_dest}: {referral_reason}"
            elif status == CaseStatusConstants.DISCHARGED:
                closure_reason = "Estabilizado y dado de alta en CSI Sarcobamba con indicaciones"
            elif status == CaseStatusConstants.ADMITTED:
                closure_reason = "Ingreso a cama de observacion / internacion transitoria"

            case = EmergencyCase(
                patient_id=patient.id,
                case_number=_unique_case_number(existing_numbers, arrived_at, rng),
                status=status,
                current_level=lvl,
                arrived_at=arrived_at,
                triaged_at=triaged_at,
                attended_at=attended_at,
                closed_at=closed_at,
                closure_reason=closure_reason,
                referral_destination=referral_dest,
                referral_reason=referral_reason,
                is_synthetic=True
            )
            db.session.add(case)
            db.session.flush()
            created_cases.append(case)

            # Signos vitales para todos los casos clasificados (y la mitad de los en espera de triaje)
            if lvl is not None or rng.random() < 0.6:
                v_lvl = lvl if lvl is not None else reason_lvl
                hr, rr, spo2, sbp, dbp, temp, cons, on_oxy, news2 = _vitals_for_level(v_lvl, np_rng)
                src = rng.choice([VitalSourceConstants.MANUAL, VitalSourceConstants.CAMERA, VitalSourceConstants.MANUAL])
                vm = VitalMeasurement(
                    case_id=case.id,
                    source=src,
                    heart_rate=float(hr),
                    respiratory_rate=float(rr),
                    spo2=float(spo2),
                    systolic_bp=float(sbp),
                    diastolic_bp=float(dbp),
                    temperature=float(temp),
                    consciousness=cons,
                    on_oxygen=on_oxy,
                    signal_quality=round(rng.uniform(4.5, 11.5), 2) if src == VitalSourceConstants.CAMERA else 1.0,
                    is_synthetic=True,
                    measured_at=triaged_at or (arrived_at + timedelta(minutes=1))
                )
                db.session.add(vm)

                # Segunda medicion en casos en atencion u observacion para mostrar historial clinico
                if status in (CaseStatusConstants.IN_CARE, CaseStatusConstants.OBSERVATION):
                    vm2 = VitalMeasurement(
                        case_id=case.id,
                        source=VitalSourceConstants.SIMULATED,
                        heart_rate=float(max(45, hr + rng.randint(-6, 6))),
                        respiratory_rate=float(max(10, rr + rng.randint(-2, 2))),
                        spo2=float(min(100, max(78, spo2 + rng.randint(-1, 2)))),
                        systolic_bp=float(max(75, sbp + rng.randint(-8, 8))),
                        diastolic_bp=float(max(45, dbp + rng.randint(-5, 5))),
                        temperature=float(temp),
                        consciousness=cons,
                        on_oxygen=on_oxy,
                        signal_quality=1.0,
                        is_synthetic=True,
                        measured_at=(attended_at or now_utc) + timedelta(minutes=rng.randint(5, 20))
                    )
                    db.session.add(vm2)

            if lvl is not None:
                is_override = (lvl in (2, 3)) and (rng.random() < 0.11) and nurse is not None
                suggested = min(5, lvl + 1) if is_override else lvl
                ta = TriageAssessment(
                    case_id=case.id,
                    rules_level=1 if lvl == 1 else 5,
                    news2_score=news2,
                    news2_level=suggested,
                    ml_level=suggested,
                    suggested_level=suggested,
                    final_level=lvl,
                    overridden_by=nurse.id if is_override else None,
                    override_reason=rng.choice(OVERRIDE_REASONS) if is_override else None,
                    ml_model_version="gradient_boosting_v1",
                    is_synthetic=True,
                    created_at=triaged_at
                )
                db.session.add(ta)

                if lvl == 1 and red_flags:
                    level1_cases.append(case)
                    rf = rng.choice(red_flags)
                    db.session.add(CaseRedFlag(case_id=case.id, red_flag_id=rf.id))

                if status == CaseStatusConstants.TRIAGED:
                    triaged_active_cases.append(case)
                    interval = 15 if lvl <= 2 else (30 if lvl == 3 else 60)
                    db.session.add(ReassessmentSchedule(
                        case_id=case.id,
                        scheduled_for=triaged_at + timedelta(minutes=interval),
                        target_interval_minutes=interval,
                        status=ReassessmentStatusConstants.PENDING,
                        is_synthetic=True
                    ))
                elif status in (CaseStatusConstants.IN_CARE, CaseStatusConstants.OBSERVATION):
                    in_care_cases.append(case)
                    if doctor:
                        db.session.add(Assignment(
                            case_id=case.id,
                            doctor_id=doctor.id,
                            assigned_at=attended_at or now_utc,
                            released_at=None,
                            is_synthetic=True
                        ))
                elif doctor and rng.random() < 0.7:
                    db.session.add(Assignment(
                        case_id=case.id,
                        doctor_id=doctor.id,
                        assigned_at=attended_at or now_utc,
                        released_at=closed_at,
                        is_synthetic=True
                    ))

        db.session.flush()

        # Alertas activas y resueltas para tablero y estacion medica (solo si hay pocas alertas)
        if Alert.query.count() < 10:
            for c in level1_cases[:2]:
                db.session.add(Alert(
                    case_id=c.id,
                    alert_type=AlertTypeConstants.RED_FLAG,
                    severity=AlertSeverityConstants.CRITICAL,
                    message_es=f"RIESGO VITAL INMEDIATO en {c.case_number}: atencion prioritaria en C-EMG-01.",
                    is_resolved=False,
                    is_synthetic=True,
                    created_at=now_utc - timedelta(minutes=rng.randint(1, 8))
                ))
            for c in triaged_active_cases[:3]:
                db.session.add(Alert(
                    case_id=c.id,
                    alert_type=AlertTypeConstants.WAIT_EXCEEDED,
                    severity=AlertSeverityConstants.HIGH,
                    message_es=f"Tiempo objetivo proximo a excederse para caso {c.case_number} (Nivel {c.current_level}).",
                    is_resolved=False,
                    is_synthetic=True,
                    created_at=now_utc - timedelta(minutes=rng.randint(2, 12))
                ))
            for c in in_care_cases[:2]:
                db.session.add(Alert(
                    case_id=c.id,
                    alert_type=AlertTypeConstants.DETERIORATION,
                    severity=AlertSeverityConstants.HIGH,
                    message_es=f"Control de variacion hemodinamica en curso para {c.case_number}.",
                    is_resolved=True,
                    acknowledged_by=doctor.id if doctor else None,
                    acknowledged_at=now_utc - timedelta(minutes=5),
                    is_synthetic=True,
                    created_at=now_utc - timedelta(minutes=20)
                ))

        db.session.commit()

        log_audit(
            action="rich_synthetic_data_generated",
            entity_name="system",
            new_values={"created_cases": to_create, "total_cases": EmergencyCase.query.count()},
            reason=f"Generacion masiva de datos clinicos sinteticos ({to_create} casos nuevos)"
        )

        print({
            "patients": Patient.query.count(),
            "emergency_cases": EmergencyCase.query.count(),
            "vital_measurements": VitalMeasurement.query.count(),
            "triage_assessments": TriageAssessment.query.count(),
            "active_assignments": Assignment.query.filter_by(released_at=None).count(),
            "active_alerts": Alert.query.filter_by(is_resolved=False).count(),
            "total_alerts": Alert.query.count(),
            "reassessment_schedules": ReassessmentSchedule.query.count()
        })


if __name__ == "__main__":
    populate_rich_database(target_total_cases=220)
