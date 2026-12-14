from app.extensions import db
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.assignment import Assignment
from tests.conftest import login_client


def test_fall_auto_classifies_and_routes_to_traumatologist(client, app):
    login_client(client, "nurse1", "nurse123")

    res_adm = client.post("/admission/new", json={
        "age": 34,
        "gender": "Masculino",
        "first_name": "Mateo",
        "last_name": "Quispe",
        "consultation_reason": "Caida / Golpe / Sospecha de Fractura o Esguince (Traumatologia)",
        "consultation_reason_detail": "Caida de escalera con dolor intenso en tobillo"
    })
    assert res_adm.status_code == 201
    case_id = res_adm.get_json()["case"]["id"]

    res_vitals = client.post(f"/admission/case/{case_id}/vitals", json={
        "heart_rate": 112,
        "respiratory_rate": 22,
        "spo2": 96,
        "systolic_bp": 135,
        "diastolic_bp": 85,
        "temperature": 36.8,
        "consciousness": "alert",
        "on_oxygen": False
    })
    assert res_vitals.status_code == 201
    payload = res_vitals.get_json()
    assert "auto_triage" in payload
    routing = payload["auto_triage"]["routing"]
    assert "Traumatologia" in routing["specialty"]
    assert routing["doctor_username"] == "doctor_trauma"
    assert routing["area_code"] in ("SP-02", "SP-01", "C-EMG-01")

    with app.app_context():
        case = db.session.get(EmergencyCase, case_id)
        assert case.current_level is not None
        assert case.status == CaseStatusConstants.TRIAGED
        assert case.destination_area_code == routing["area_code"]
        assign = Assignment.query.filter_by(case_id=case_id, released_at=None).first()
        assert assign is not None
        assert assign.doctor.username == "doctor_trauma"


def test_burn_camera_lesion_auto_routes_to_surgery_burns(client, app):
    login_client(client, "nurse1", "nurse123")

    res_adm = client.post("/admission/new", json={
        "age": 29,
        "gender": "Femenino",
        "first_name": "Lucia",
        "last_name": "Torrez",
        "consultation_reason": "Quemadura Termica / Curacion y Manejo de Flictenas"
    })
    assert res_adm.status_code == 201
    case_id = res_adm.get_json()["case"]["id"]

    res_apply = client.post(f"/rppg/apply-lesion/{case_id}", json={
        "lesion_code": "quemadura_termica",
        "title_es": "Quemadura Termica / Flictena (1er - 2do Grado)",
        "estimated_depth_mm": 1.6,
        "confidence_percent": 91.5,
        "consultation_reason_es": "Quemadura Termica con Flictenas - Curacion Esteril (IA Vision)",
        "flag_massive_bleeding": False
    })
    assert res_apply.status_code == 200
    data = res_apply.get_json()
    routing = data["auto_triage"]["routing"]
    assert "Quemados" in routing["specialty"] or "Cirugia" in routing["specialty"]
    assert routing["doctor_username"] == "doctor_cirugia"
    assert routing["area_code"] in ("SP-01", "C-EMG-02")
