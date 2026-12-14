from app.models.audit_log import AuditLog
from app.services.audit_service import log_audit
from tests.conftest import login_client

def test_audit_log_creation(app):
    with app.app_context():
        log = log_audit(
            action="case_created",
            entity_name="emergency_case",
            entity_id=101,
            new_values={"case_number": "CASO-2026-001", "level": 2},
            reason="Registro inicial de paciente en triaje",
            ip_address="192.168.1.50"
        )
        assert log.id is not None
        assert log.action == "case_created"
        assert log.entity_name == "emergency_case"
        assert log.entity_id == 101
        assert log.new_values["level"] == 2
        assert log.ip_address == "192.168.1.50"
        assert log.created_at is not None

def test_audit_log_with_authenticated_user(app, client):
    login_client(client, "doctor1", "doctor123")
    with client.session_transaction() as sess:
        assert "_user_id" in sess

    with app.test_request_context():
        login_client(client, "doctor1", "doctor123")
        res = client.get("/auth/me")
        user_id = res.get_json()["user"]["id"]

        log = log_audit(
            action="vital_signs_recorded",
            entity_name="vital_measurement",
            entity_id=202,
            reason="Control de rutina",
            user_id=user_id
        )
        assert log.user_id == user_id
        assert log.user.username == "doctor1"

def test_config_threshold_defaults(app):
    from app.models.config_threshold import ConfigThreshold
    with app.app_context():
        thresholds = ConfigThreshold.query.all()
        assert len(thresholds) >= 15
        keys = [t.config_key for t in thresholds]
        assert "target_time_level_1_minutes" in keys
        assert "area_saturation_threshold_percent" in keys
        assert "extreme_hr_low" in keys

