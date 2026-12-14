from app.models.config_threshold import ConfigThreshold
from app.models.audit_log import AuditLog
from app.models.user import User, RoleConstants
from app.services.triage_engine import get_target_time_minutes
from tests.conftest import login_client

def test_admin_modifies_threshold_in_hot_reload(client, app):
    login_client(client, "admin1", "admin123")

    with app.app_context():
        t = ConfigThreshold.query.filter_by(config_key="target_time_level_2_minutes").first()
        initial_val = t.value_numeric
        tid = t.id

    res = client.post("/admin/thresholds", json={
        "threshold_id": tid,
        "value_numeric": 25.0
    })
    assert res.status_code == 200

    with app.app_context():
        new_val = get_target_time_minutes(2)
        assert new_val == 25

        audit = AuditLog.query.filter_by(action="threshold_updated", entity_id=tid).first()
        assert audit is not None
        assert audit.old_values["value_numeric"] == initial_val
        assert audit.new_values["value_numeric"] == 25.0

def test_analytics_dashboard_rbac_and_kpis(client, app):
    login_client(client, "nurse1", "nurse123")
    res_nurse = client.get("/analytics/dashboard", headers={"Accept": "application/json"})
    assert res_nurse.status_code == 403

    client.post("/auth/logout")
    login_client(client, "director1", "director123")
    res_dir = client.get("/analytics/dashboard", headers={"Accept": "application/json"})
    assert res_dir.status_code == 200
    metrics = res_dir.get_json()["metrics"]
    assert "total_cases" in metrics
    assert "avg_door_to_triage_minutes" in metrics
    assert "level_counts" in metrics
    assert "capacity" in metrics

def test_admin_user_creation(client, app):
    login_client(client, "admin1", "admin123")
    res_create = client.post("/admin/users", json={
        "username": "doc_specialist",
        "password": "securepass123",
        "full_name": "Dra. Carmen Mendoza",
        "role": RoleConstants.DOCTOR
    })
    assert res_create.status_code == 201

    with app.app_context():
        u = User.query.filter_by(username="doc_specialist").first()
        assert u is not None
        assert u.role == RoleConstants.DOCTOR

