from app.extensions import socketio, db
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.alert import Alert, AlertTypeConstants, AlertSeverityConstants
from app.services.admission_service import register_patient, create_case_for_patient, record_vitals
from app.services.triage_engine import confirm_triage_assessment
from app.services.alert_service import create_alert, acknowledge_alert, get_active_alerts
from app.blueprints.board.routes import get_prioritized_queue
from tests.conftest import login_client

def test_prioritized_queue_ordering(app):
    with app.app_context():
        p1 = register_patient(age=50, gender="Masculino", first_name="Paciente", last_name="Nivel3")
        c1 = create_case_for_patient(p1.id)
        c1.current_level = 3
        c1.status = CaseStatusConstants.TRIAGED

        p2 = register_patient(age=60, gender="Femenino", first_name="Paciente", last_name="Nivel1")
        c2 = create_case_for_patient(p2.id)
        c2.current_level = 1
        c2.status = CaseStatusConstants.TRIAGED

        p3 = register_patient(age=40, gender="Masculino", first_name="Paciente", last_name="Nivel2")
        c3 = create_case_for_patient(p3.id)
        c3.current_level = 2
        c3.status = CaseStatusConstants.TRIAGED

        db.session.commit()

        queue = get_prioritized_queue()
        levels = [item["current_level"] for item in queue if item["current_level"] is not None]
        assert levels[0] == 1
        assert levels[1] == 2
        assert levels[2] == 3

def test_socket_connection_and_rooms(app):
    client = socketio.test_client(app, flask_test_client=app.test_client())
    assert client.is_connected()

    client.emit("join", {"room": "emergency_board"})
    received = client.get_received()
    names = [msg["name"] for msg in received]
    assert "room_joined" in names

def test_alert_lifecycle_and_broadcast(app):
    with app.app_context():
        p = register_patient(age=70, gender="Masculino", first_name="Abuelo", last_name="Gomez")
        case = create_case_for_patient(p.id)

        alert = create_alert(
            case_id=case.id,
            alert_type=AlertTypeConstants.DETERIORATION,
            severity=AlertSeverityConstants.CRITICAL,
            message_es="Deterioro hemodinamico subito: Caida de PAS a 70 mmHg"
        )
        assert alert.id is not None
        assert alert.is_resolved is False

        active = get_active_alerts()
        assert any(a.id == alert.id for a in active)

        from app.models.user import User
        user = User.query.first()
        ack = acknowledge_alert(alert.id, user.id)
        assert ack.is_resolved is True
        assert ack.acknowledged_by == user.id

def test_board_api_endpoints(client, app):
    login_client(client, "doctor1", "doctor123")

    res_q = client.get("/board/api/queue", headers={"Accept": "application/json"})
    assert res_q.status_code == 200
    data_q = res_q.get_json()
    assert "queue" in data_q
    assert isinstance(data_q["queue"], list)

    res_a = client.get("/board/api/alerts", headers={"Accept": "application/json"})
    assert res_a.status_code == 200
    data_a = res_a.get_json()
    assert "alerts" in data_a
