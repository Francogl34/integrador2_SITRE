from datetime import datetime, timezone
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import VitalMeasurement, VitalSourceConstants, ConsciousnessConstants
from app.models.reassessment_schedule import ReassessmentSchedule, ReassessmentStatusConstants
from app.models.alert import Alert, AlertTypeConstants
from app.models.assignment import Assignment
from app.services.admission_service import register_patient, create_case_for_patient, record_vitals
from app.services.triage_engine import confirm_triage_assessment
from app.services.reassessment_service import (
    schedule_case_reassessment,
    check_deterioration_on_new_vitals,
    get_reassessment_interval_minutes
)
from app.services.simulator_service import simulate_monitor_tick
from tests.conftest import login_client

def test_reassessment_scheduling(app):
    with app.app_context():
        assert get_reassessment_interval_minutes(2) == 15
        assert get_reassessment_interval_minutes(3) == 30
        assert get_reassessment_interval_minutes(4) == 60

        p = register_patient(age=50, gender="Masculino", first_name="Felix", last_name="Patzi")
        case = create_case_for_patient(p.id)

        sched = schedule_case_reassessment(case.id, level=2)
        assert sched.id is not None
        assert sched.target_interval_minutes == 15
        assert sched.status == ReassessmentStatusConstants.PENDING

def test_deterioration_alert_trigger(app):
    with app.app_context():
        p = register_patient(age=62, gender="Femenino", first_name="Beatriz", last_name="Capobianco")
        case = create_case_for_patient(p.id)

        v1 = record_vitals(
            case_id=case.id,
            heart_rate=78,
            respiratory_rate=16,
            spo2=98,
            systolic_bp=120,
            temperature=36.8,
            consciousness="alert",
            on_oxygen=False
        )
        confirm_triage_assessment(case.id, final_level=4, override_reason="Evaluacion inicial en triaje")
        assert case.current_level == 4

        v2 = record_vitals(
            case_id=case.id,
            heart_rate=135,
            respiratory_rate=28,
            spo2=86,
            systolic_bp=82,
            temperature=39.4,
            consciousness="confusion",
            on_oxygen=True
        )

        alert = Alert.query.filter_by(case_id=case.id, alert_type=AlertTypeConstants.DETERIORATION).first()
        assert alert is not None
        assert "Deterioro clinico" in alert.message_es
        assert case.current_level == 1

def test_simulator_monitor_tick(app):
    with app.app_context():
        p = register_patient(age=45, gender="Masculino", first_name="Alvaro", last_name="Garcia")
        case = create_case_for_patient(p.id)

        v_sim = simulate_monitor_tick(case.id, deteriorate=False)
        assert v_sim.source == VitalSourceConstants.SIMULATED
        assert v_sim.is_synthetic is True
        assert v_sim.heart_rate is not None

def test_doctor_workflow_endpoints(client, app):
    login_client(client, "doctor1", "doctor123")

    with app.app_context():
        p = register_patient(age=55, gender="Femenino", first_name="Gabriela", last_name="Montano")
        case = create_case_for_patient(p.id)
        case.status = CaseStatusConstants.TRIAGED
        case.current_level = 2
        case_id = case.id
        from app.extensions import db
        db.session.commit()

    res_claim = client.post(f"/doctor/claim-case/{case_id}", headers={"Accept": "application/json"})
    assert res_claim.status_code == 200

    with app.app_context():
        c = db.session.get(EmergencyCase, case_id)
        assert c.status == CaseStatusConstants.IN_CARE
        assign = Assignment.query.filter_by(case_id=case_id, released_at=None).first()
        assert assign is not None
        assert assign.doctor.username == "doctor1"

    res_discharge = client.post(f"/doctor/case/{case_id}/update-status", json={
        "status": "discharged",
        "closure_reason": "Mejoria clinica evidente tras medicacion"
    })
    assert res_discharge.status_code == 200

    with app.app_context():
        c = db.session.get(EmergencyCase, case_id)
        assert c.status == CaseStatusConstants.DISCHARGED
        assert c.closure_reason == "Mejoria clinica evidente tras medicacion"
        assign = Assignment.query.filter_by(case_id=case_id, released_at=None).first()
        assert assign is None
