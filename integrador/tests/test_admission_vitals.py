import pytest
from app.models.patient import Patient
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import VitalMeasurement, VitalSourceConstants, ConsciousnessConstants
from app.models.red_flag import RedFlag, CaseRedFlag
from app.models.audit_log import AuditLog
from app.services.admission_service import (
    register_patient,
    create_case_for_patient,
    record_vitals,
    assign_case_red_flags
)
from tests.conftest import login_client

def test_pediatric_patient_rejected(app):
    with app.app_context():
        with pytest.raises(ValueError) as exc:
            register_patient(age=17, gender="Masculino", first_name="Menor", last_name="De Edad")
        assert "exclusivamente a pacientes adultos" in str(exc.value)

def test_register_identified_patient_and_case(app):
    with app.app_context():
        p = register_patient(
            age=45,
            gender="Femenino",
            national_id="4589201",
            first_name="Juana",
            last_name="Perez"
        )
        assert p.id is not None
        assert p.is_synthetic is True
        assert p.is_anonymous is False
        assert p.get_full_name() == "Juana Perez"

        case = create_case_for_patient(p.id)
        assert case.id is not None
        assert case.case_number.startswith("CASO-")
        assert case.status == CaseStatusConstants.WAITING_TRIAGE
        assert case.is_synthetic is True

def test_register_anonymous_patient(app):
    with app.app_context():
        p = register_patient(age=30, gender="Masculino", is_anonymous=True)
        assert p.is_anonymous is True
        assert "Paciente NN #" in p.get_full_name()
        case = create_case_for_patient(p.id)
        assert case.patient_id == p.id

def test_record_manual_vitals(app):
    with app.app_context():
        p = register_patient(age=50, gender="Masculino", first_name="Ramiro", last_name="Vargas")
        case = create_case_for_patient(p.id)

        vm = record_vitals(
            case_id=case.id,
            source=VitalSourceConstants.MANUAL,
            heart_rate=88.0,
            respiratory_rate=18.0,
            spo2=96.0,
            systolic_bp=125.0,
            diastolic_bp=82.0,
            temperature=37.1,
            consciousness=ConsciousnessConstants.ALERT,
            on_oxygen=False
        )

        assert vm.id is not None
        assert vm.case_id == case.id
        assert vm.heart_rate == 88.0
        assert vm.spo2 == 96.0
        assert vm.is_synthetic is True
        assert vm.signal_quality == 1.0

        audit = AuditLog.query.filter_by(entity_name="vital_measurement", entity_id=vm.id).first()
        assert audit is not None
        assert audit.action == "vital_recorded"

def test_assign_red_flags(app):
    with app.app_context():
        from scripts.seed_database import seed_red_flags
        seed_red_flags()

        p = register_patient(age=62, gender="Femenino", first_name="Rosa", last_name="Quisbert")
        case = create_case_for_patient(p.id)

        flags = RedFlag.query.limit(2).all()
        flag_ids = [f.id for f in flags]

        assigned = assign_case_red_flags(case.id, flag_ids)
        assert len(assigned) == 2

        case_flags = CaseRedFlag.query.filter_by(case_id=case.id).all()
        assert len(case_flags) == 2

def test_admission_api_endpoints(client, app):
    login_client(client, "nurse1", "nurse123")

    res_post = client.post("/admission/new", json={
        "age": 40,
        "gender": "Masculino",
        "first_name": "Mario",
        "last_name": "Condori",
        "national_id": "7812903"
    })
    assert res_post.status_code == 201
    data = res_post.get_json()
    case_id = data["case"]["id"]

    res_vitals = client.post(f"/admission/case/{case_id}/vitals", json={
        "heart_rate": 78,
        "respiratory_rate": 16,
        "spo2": 98,
        "systolic_bp": 115,
        "diastolic_bp": 75,
        "temperature": 36.6,
        "consciousness": "alert",
        "on_oxygen": False
    })
    assert res_vitals.status_code == 201
    assert res_vitals.get_json()["measurement"]["heart_rate"] == 78.0

    res_case = client.get(f"/admission/case/{case_id}", headers={"Accept": "application/json"})
    assert res_case.status_code == 200
    detail = res_case.get_json()
    assert detail["case"]["id"] == case_id
    assert detail["latest_vitals"]["spo2"] == 98.0
