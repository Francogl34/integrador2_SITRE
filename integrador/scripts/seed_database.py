import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.extensions import db
from app.models.user import User, RoleConstants
from app.models.config_threshold import ConfigThreshold
from app.services.auth_service import create_user
from app.services.audit_service import log_audit

DEFAULT_THRESHOLDS = [
    {
        "category": "target_times",
        "config_key": "target_time_level_1_minutes",
        "value_numeric": 0.0,
        "unit": "minutos",
        "description_es": "Tiempo objetivo de atencion para Nivel 1 (Resucitacion)"
    },
    {
        "category": "target_times",
        "config_key": "target_time_level_2_minutes",
        "value_numeric": 10.0,
        "unit": "minutos",
        "description_es": "Tiempo objetivo de atencion para Nivel 2 (Emergencia)"
    },
    {
        "category": "target_times",
        "config_key": "target_time_level_3_minutes",
        "value_numeric": 60.0,
        "unit": "minutos",
        "description_es": "Tiempo objetivo de atencion para Nivel 3 (Urgencia)"
    },
    {
        "category": "target_times",
        "config_key": "target_time_level_4_minutes",
        "value_numeric": 120.0,
        "unit": "minutos",
        "description_es": "Tiempo objetivo de atencion para Nivel 4 (Urgencia Menor)"
    },
    {
        "category": "target_times",
        "config_key": "target_time_level_5_minutes",
        "value_numeric": 240.0,
        "unit": "minutos",
        "description_es": "Tiempo objetivo de atencion para Nivel 5 (No Urgente)"
    },
    {
        "category": "reassessment",
        "config_key": "reassessment_interval_level_2_minutes",
        "value_numeric": 15.0,
        "unit": "minutos",
        "description_es": "Intervalo de reevaluacion clinica para Nivel 2"
    },
    {
        "category": "reassessment",
        "config_key": "reassessment_interval_level_3_minutes",
        "value_numeric": 30.0,
        "unit": "minutos",
        "description_es": "Intervalo de reevaluacion clinica para Nivel 3"
    },
    {
        "category": "reassessment",
        "config_key": "reassessment_interval_level_4_minutes",
        "value_numeric": 60.0,
        "unit": "minutos",
        "description_es": "Intervalo de reevaluacion clinica para Nivel 4"
    },
    {
        "category": "reassessment",
        "config_key": "reassessment_interval_level_5_minutes",
        "value_numeric": 120.0,
        "unit": "minutos",
        "description_es": "Intervalo de reevaluacion clinica para Nivel 5"
    },
    {
        "category": "capacity",
        "config_key": "area_saturation_threshold_percent",
        "value_numeric": 85.0,
        "unit": "%",
        "description_es": "Porcentaje de ocupacion de area para alerta de saturacion"
    },
    {
        "category": "rppg",
        "config_key": "rppg_min_snr_db",
        "value_numeric": 1.5,
        "unit": "dB",
        "description_es": "Umbral minimo de SNR para aceptar senal rPPG de camara"
    },
    {
        "category": "vital_extremes",
        "config_key": "extreme_hr_low",
        "value_numeric": 40.0,
        "unit": "lpm",
        "description_es": "Frecuencia cardiaca minima critica para Nivel 1 inmediato"
    },
    {
        "category": "vital_extremes",
        "config_key": "extreme_hr_high",
        "value_numeric": 140.0,
        "unit": "lpm",
        "description_es": "Frecuencia cardiaca maxima critica para Nivel 1 inmediato"
    },
    {
        "category": "vital_extremes",
        "config_key": "extreme_spo2_low",
        "value_numeric": 85.0,
        "unit": "%",
        "description_es": "Saturacion de oxigeno minima critica para Nivel 1 inmediato"
    },
    {
        "category": "vital_extremes",
        "config_key": "extreme_sbp_low",
        "value_numeric": 80.0,
        "unit": "mmHg",
        "description_es": "Presion arterial sistolica minima critica para Nivel 1 inmediato"
    },
    {
        "category": "triage_mapping",
        "config_key": "news2_level_1_min_score",
        "value_numeric": 7.0,
        "unit": "puntos",
        "description_es": "Puntaje NEWS2 minimo para clasificar en Nivel 1"
    },
    {
        "category": "triage_mapping",
        "config_key": "news2_level_2_min_score",
        "value_numeric": 5.0,
        "unit": "puntos",
        "description_es": "Puntaje NEWS2 minimo para clasificar en Nivel 2"
    },
    {
        "category": "triage_mapping",
        "config_key": "news2_level_3_min_score",
        "value_numeric": 3.0,
        "unit": "puntos",
        "description_es": "Puntaje NEWS2 minimo para clasificar en Nivel 3"
    },
    {
        "category": "triage_mapping",
        "config_key": "news2_level_4_min_score",
        "value_numeric": 1.0,
        "unit": "puntos",
        "description_es": "Puntaje NEWS2 minimo para clasificar en Nivel 4"
    }
]

DEFAULT_USERS = [
    ("nurse1", "nurse123", "Lic. Maria Quispe", RoleConstants.NURSE),
    ("doctor1", "doctor123", "Dr. Carlos Mamani", RoleConstants.DOCTOR),
    ("doctor_trauma", "trauma123", "Dr. Javier Mendoza (Traumatologo)", RoleConstants.DOCTOR),
    ("doctor_cirugia", "cirugia123", "Dra. Valeria Soto (Cirugia y Quemados)", RoleConstants.DOCTOR),
    ("doctor_cardio", "cardio123", "Dr. Andres Rios (Emergenciologia y Cardiologia)", RoleConstants.DOCTOR),
    ("doctor_gineco", "gineco123", "Dra. Patricia Guzman (Ginecologia y Obstetricia)", RoleConstants.DOCTOR),
    ("manager1", "manager123", "Ing. Pedro Flores", RoleConstants.AREA_MANAGER),
    ("director1", "director123", "Dra. Elena Condori", RoleConstants.DIRECTOR),
    ("admin1", "admin123", "Administrador del Sistema", RoleConstants.ADMIN),
]

DEFAULT_USER_SPECIALTIES = {
    "doctor1": "Medicina Interna y Urgencias Generales",
    "doctor_trauma": "Traumatologia y Ortopedia",
    "doctor_cirugia": "Cirugia Menor, Quemados y Curaciones",
    "doctor_cardio": "Emergenciologia y Cardiologia",
    "doctor_gineco": "Ginecologia y Obstetricia",
}

DEFAULT_RED_FLAGS = [
    {"code": "CARDIAC_ARREST", "category": "circulatory", "description_es": "Parada cardiorrespiratoria inminente o confirmada"},
    {"code": "AIRWAY_OBSTRUCTION", "category": "respiratory", "description_es": "Obstruccion severa de la via aerea o estridor laringeo"},
    {"code": "ACTIVE_CONVULSION", "category": "neurological", "description_es": "Convulsion activa o estatus epileptico"},
    {"code": "SEVERE_SHOCK", "category": "circulatory", "description_es": "Shock severo o perfusion periferica ausente"},
    {"code": "COMA", "category": "neurological", "description_es": "Coma / No responde o responde exclusivamente a estimulos dolorosos"},
    {"code": "MASSIVE_HEMORRHAGE", "category": "circulatory", "description_es": "Hemorragia externa o interna masiva no controlada"},
    {"code": "RESPIRATORY_EXHAUSTION", "category": "respiratory", "description_es": "Agotamiento respiratorio extremo con cianosis"}
]

from app.models.red_flag import RedFlag
from app.models.resource_area import ResourceArea, AreaTypeConstants, AreaStateConstants
from app.models.equipment import Equipment, EquipmentTypeConstants, EquipmentStateConstants

def seed_resources():
    areas_spec = [
        (AreaTypeConstants.EMERGENCY_BED, "C-EMG-", [
            "Cubiculo 1 - Reanimacion y Paro (CSI Sarcobamba)",
            "Cubiculo 2 - Procedimientos y Suturas (CSI Sarcobamba)",
            "Cubiculo 3 - Hidratacion y Oxigeno (CSI Sarcobamba)",
            "Cama Urgencias Red 2do Nivel (Hosp. del Norte)",
            "Cama Urgencias Red 2do Nivel (Hosp. del Norte)",
            "Cama Urgencias Red 2do Nivel (Hosp. del Sur)",
            "Cama Urgencias Red 2do Nivel (Hosp. del Sur)",
            "Cama Urgencias Red 3er Nivel (Hosp. Viedma)",
            "Cama Urgencias Red 3er Nivel (Hosp. Viedma)",
            "Cama Urgencias Red 3er Nivel (Hosp. Viedma)"
        ]),
        (AreaTypeConstants.ICU_BED, "C-UTI-", [
            f"Cama UTI Red Referencia Hosp. Viedma {i:02d}" for i in range(1, 9)
        ]),
        (AreaTypeConstants.OBSERVATION_BED, "C-OBS-", [
            "Cama Observacion Corta Adultos 01 (CSI Sarcobamba)",
            "Cama Observacion Corta Adultos 02 (CSI Sarcobamba)",
            "Cama Observacion Corta Adultos 03 (CSI Sarcobamba)",
            "Cama Observacion Corta Adultos 04 (CSI Sarcobamba)",
            "Cama Observacion Materno-Obstetrica 01 (CSI Sarcobamba)",
            "Cama Observacion Materno-Obstetrica 02 (CSI Sarcobamba)"
        ]),
        (AreaTypeConstants.OPERATING_ROOM, "QX-", [
            "Quirofano Red Hosp. del Norte 01",
            "Quirofano Red Hosp. del Norte 02",
            "Quirofano Red Hosp. Viedma 01",
            "Quirofano Red Hosp. Viedma 02"
        ]),
        (AreaTypeConstants.PROCEDURE_ROOM, "SP-", [
            "Sala de Curaciones y Suturas (CSI Sarcobamba)",
            "Sala de Inmovilizacion y Lavados (CSI Sarcobamba)"
        ])
    ]
    for atype, code_prefix, names in areas_spec:
        for i, name in enumerate(names, start=1):
            code = f"{code_prefix}{i:02d}"
            existing = ResourceArea.query.filter_by(code=code).first()
            if not existing:
                ra = ResourceArea(
                    area_type=atype,
                    code=code,
                    name_es=name,
                    state=AreaStateConstants.FREE,
                    is_synthetic=True
                )
                db.session.add(ra)

    eq_spec = [
        (EquipmentTypeConstants.MONITOR, "MON-", "Sala de Urgencias Cubiculos CSI Sarcobamba", 8),
        (EquipmentTypeConstants.VENTILATOR, "VM-", "Soporte Ventilatorio / Ambulancia AMB-01", 6),
        (EquipmentTypeConstants.DEFIBRILLATOR, "DESF-", "Carro de Paro Urgencias 24h CSI Sarcobamba", 4),
        (EquipmentTypeConstants.INFUSION_PUMP, "BI-", "Sala de Urgencias / Observacion CSI Sarcobamba", 6),
        (EquipmentTypeConstants.XRAY, "RX-", "Servicio Radiologia (Mar/Jue 08:00-20:00)", 2),
        (EquipmentTypeConstants.ULTRASOUND, "ECO-", "Servicio Ecografia (Mar/Jue 08:00-20:00)", 3),
        (EquipmentTypeConstants.CT_SCANNER, "TAC-", "Red de Referencia 3er Nivel Hosp. Viedma", 1)
    ]
    for eq_type, code_prefix, loc, count in eq_spec:
        for i in range(1, count + 1):
            code = f"{code_prefix}{i:02d}"
            existing = Equipment.query.filter_by(code=code).first()
            if not existing:
                eq = Equipment(
                    equipment_type=eq_type,
                    code=code,
                    location_es=f"{loc} #{i:02d}",
                    state=EquipmentStateConstants.AVAILABLE,
                    is_synthetic=True
                )
                db.session.add(eq)

    db.session.commit()

def seed_red_flags():
    for item in DEFAULT_RED_FLAGS:
        existing = RedFlag.query.filter_by(code=item["code"]).first()
        if not existing:
            rf = RedFlag(**item)
            db.session.add(rf)
    db.session.commit()

def seed_thresholds():
    for item in DEFAULT_THRESHOLDS:
        existing = ConfigThreshold.query.filter_by(config_key=item["config_key"]).first()
        if not existing:
            row = ConfigThreshold(**item)
            db.session.add(row)
    db.session.commit()

def seed_users():
    for username, password, full_name, role in DEFAULT_USERS:
        existing = User.query.filter_by(username=username).first()
        if not existing:
            create_user(username, password, full_name, role)

from app.models.patient import Patient
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import VitalMeasurement, VitalSourceConstants, ConsciousnessConstants
from app.models.triage_assessment import TriageAssessment
from app.services.admission_service import generate_case_number
from datetime import datetime, timezone, timedelta
import random

def seed_synthetic_cases(target_count=200):
    current_count = EmergencyCase.query.count()
    if current_count >= target_count:
        return

    to_create = target_count - current_count
    first_names_m = ["Carlos", "Juan", "Mario", "Pedro", "Jorge", "Luis", "Ramiro", "Santos", "Zenon", "David"]
    first_names_f = ["Maria", "Juana", "Elena", "Rosa", "Clara", "Beatriz", "Gabriela", "Ana", "Lucia", "Patricia"]
    last_names = ["Mamani", "Quispe", "Flores", "Condori", "Choque", "Vargas", "Rojas", "Gutierrez", "Lopez", "Mendoza"]

    levels = [1] * int(to_create * 0.08) + [2] * int(to_create * 0.17) + [3] * int(to_create * 0.35) + [4] * int(to_create * 0.28) + [5] * int(to_create * 0.12)
    while len(levels) < to_create:
        levels.append(3)
    random.shuffle(levels)

    now_utc = datetime.now(timezone.utc)

    for i in range(to_create):
        lvl = levels[i]
        is_anon = (random.random() < 0.10)
        gender = random.choice(["Masculino", "Femenino"])
        age = random.randint(18, 88)

        otb_pool = ["OTB Sarcobamba", "OTB Condebamba", "OTB Queru Queru", "OTB Temporal", "OTB Mayorazgo", "OTB Cala Cala", "OTB Cona Cona", "OTB Sarco Central"]
        reasons_pool = [
            "Infeccion Respiratoria Aguda (IRA) / Disnea",
            "Gastroenteritis Aguda / Deshidratacion",
            "Mordedura Canina / Curacion (Sospecha Rabia)",
            "Traumatismo Craneoencefalico / Herida en Cabeza",
            "Crisis Hipertensiva",
            "Dolor Abdominal Agudo / Evaluacion"
        ]

        if is_anon:
            p = Patient(
                age=age,
                gender=gender,
                is_anonymous=True,
                is_synthetic=True,
                sus_code="SUS-EMERGENCIA-LEY1152",
                otb_origin="Distrito 3 - Desconocida",
                consultation_reason="Urgencia sin identificacion"
            )
        else:
            fn = random.choice(first_names_m if gender == "Masculino" else first_names_f)
            ln = random.choice(last_names)
            ci = f"{random.randint(2000000, 9999999)} CB"
            p = Patient(
                national_id=ci,
                first_name=fn,
                last_name=ln,
                age=age,
                gender=gender,
                is_anonymous=False,
                is_synthetic=True,
                soaps_code=f"SOAPS-2026-{random.randint(10000, 99999)}",
                sus_code=f"SUS-CBBA-{random.randint(100000, 999999)}",
                otb_origin=random.choice(otb_pool),
                consultation_reason=random.choice(reasons_pool)
            )

        db.session.add(p)
        db.session.flush()

        arr_offset = random.randint(5, 480)
        arrived_at = now_utc - timedelta(minutes=arr_offset)
        triaged_at = arrived_at + timedelta(minutes=random.randint(3, 20))

        if lvl == 1:
            hr = random.choice([38, 142, 155])
            rr = random.choice([7, 32, 38])
            spo2 = random.randint(75, 87)
            sbp = random.choice([75, 230])
            dbp = int(sbp * 0.6)
            temp = random.choice([34.5, 39.4])
            cons = random.choice([ConsciousnessConstants.CONFUSION, ConsciousnessConstants.UNRESPONSIVE])
            on_oxy = True
        elif lvl == 2:
            hr = random.choice([45, 118, 128])
            rr = random.choice([10, 23, 26])
            spo2 = random.randint(90, 93)
            sbp = random.choice([95, 195])
            dbp = int(sbp * 0.65)
            temp = random.choice([35.5, 38.8])
            cons = random.choice([ConsciousnessConstants.ALERT, ConsciousnessConstants.CONFUSION])
            on_oxy = random.choice([True, False])
        elif lvl == 3:
            hr = random.randint(92, 108)
            rr = random.randint(18, 22)
            spo2 = random.randint(94, 95)
            sbp = random.randint(110, 138)
            dbp = int(sbp * 0.68)
            temp = round(random.uniform(37.4, 38.2), 1)
            cons = ConsciousnessConstants.ALERT
            on_oxy = False
        elif lvl == 4:
            hr = random.randint(65, 88)
            rr = random.randint(14, 18)
            spo2 = random.randint(96, 98)
            sbp = random.randint(115, 130)
            dbp = int(sbp * 0.7)
            temp = round(random.uniform(36.5, 37.4), 1)
            cons = ConsciousnessConstants.ALERT
            on_oxy = False
        else:
            hr = random.randint(68, 78)
            rr = random.randint(14, 16)
            spo2 = random.randint(98, 100)
            sbp = random.randint(118, 125)
            dbp = int(sbp * 0.7)
            temp = round(random.uniform(36.4, 37.0), 1)
            cons = ConsciousnessConstants.ALERT
            on_oxy = False

        status_pool = [CaseStatusConstants.TRIAGED, CaseStatusConstants.IN_CARE, CaseStatusConstants.OBSERVATION, CaseStatusConstants.DISCHARGED]
        status = random.choice(status_pool)

        case = EmergencyCase(
            patient_id=p.id,
            case_number=generate_case_number(),
            status=status,
            current_level=lvl,
            arrived_at=arrived_at,
            triaged_at=triaged_at,
            attended_at=triaged_at + timedelta(minutes=random.randint(5, 45)) if status != CaseStatusConstants.TRIAGED else None,
            is_synthetic=True
        )
        db.session.add(case)
        db.session.flush()

        vm = VitalMeasurement(
            case_id=case.id,
            source=random.choice([VitalSourceConstants.MANUAL, VitalSourceConstants.CAMERA, VitalSourceConstants.SIMULATED]),
            heart_rate=float(hr),
            respiratory_rate=float(rr),
            spo2=float(spo2),
            systolic_bp=float(sbp),
            diastolic_bp=float(dbp),
            temperature=float(temp),
            consciousness=cons,
            on_oxygen=on_oxy,
            signal_quality=random.uniform(4.0, 12.0),
            is_synthetic=True,
            measured_at=triaged_at
        )
        db.session.add(vm)

        ta = TriageAssessment(
            case_id=case.id,
            rules_level=lvl if lvl == 1 else 5,
            news2_score=8 if lvl == 1 else (5 if lvl == 2 else (3 if lvl == 3 else (1 if lvl == 4 else 0))),
            news2_level=lvl,
            ml_level=lvl,
            suggested_level=lvl,
            final_level=lvl,
            ml_model_version="gradient_boosting_v1",
            is_synthetic=True,
            created_at=triaged_at
        )
        db.session.add(ta)

    db.session.commit()

def run_seed():
    app = create_app()
    with app.app_context():
        db.create_all()
        seed_thresholds()
        seed_users()
        seed_red_flags()
        seed_resources()
        seed_synthetic_cases(200)
        log_audit(
            action="database_seeded",
            entity_name="system",
            reason="Carga inicial de usuarios y umbrales configurables"
        )

if __name__ == "__main__":
    run_seed()
