import pytest
from flask import Blueprint, jsonify
from app.extensions import db
from app.models.user import User, RoleConstants
from app.models.audit_log import AuditLog
from app.services.auth_service import role_required, create_user
from tests.conftest import login_client

def test_user_password_hashing(app):
    with app.app_context():
        user = User(username="testuser", full_name="Test User", role=RoleConstants.NURSE)
        user.set_password("secretpass123")
        assert user.password_hash != "secretpass123"
        assert user.check_password("secretpass123") is True
        assert user.check_password("wrongpass") is False

def test_user_duplicate_username_fails(app):
    with app.app_context():
        with pytest.raises(ValueError) as exc:
            create_user("nurse1", "anotherpass", "Duplicate Nurse", RoleConstants.NURSE)
        assert "ya existe" in str(exc.value)

def test_login_success(client, app):
    res = login_client(client, "nurse1", "nurse123")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "success"
    assert data["user"]["username"] == "nurse1"
    assert data["user"]["role"] == "nurse"

    with app.app_context():
        audit = AuditLog.query.filter_by(action="login_success").order_by(AuditLog.id.desc()).first()
        assert audit is not None
        assert audit.user.username == "nurse1"

def test_login_failure_invalid_credentials(client, app):
    res = login_client(client, "nurse1", "wrongpassword")
    assert res.status_code == 401
    data = res.get_json()
    assert data["status"] == "error"

    with app.app_context():
        audit = AuditLog.query.filter_by(action="login_failure").order_by(AuditLog.id.desc()).first()
        assert audit is not None
        assert "nurse1" in audit.reason

def test_me_endpoint_requires_auth(client):
    res = client.get("/auth/me")
    assert res.status_code == 302 or res.status_code == 401

    login_client(client, "doctor1", "doctor123")
    res_auth = client.get("/auth/me")
    assert res_auth.status_code == 200
    assert res_auth.get_json()["user"]["username"] == "doctor1"

def test_logout(client, app):
    login_client(client, "admin1", "admin123")
    res = client.post("/auth/logout", headers={"Accept": "application/json"})
    assert res.status_code == 200

    res_me = client.get("/auth/me")
    assert res_me.status_code in [302, 401]

    with app.app_context():
        audit = AuditLog.query.filter_by(action="logout").order_by(AuditLog.id.desc()).first()
        assert audit is not None

def test_rbac_protection(app, client):
    res_anon = client.get("/admission/new", headers={"Accept": "application/json"})
    assert res_anon.status_code in [302, 401]

    login_client(client, "doctor1", "doctor123")
    res_forbidden = client.get("/admission/new", headers={"Accept": "application/json"})
    assert res_forbidden.status_code == 403

    client.post("/auth/logout")
    login_client(client, "nurse1", "nurse123")
    res_nurse = client.get("/admission/new")
    assert res_nurse.status_code == 200


def test_all_default_roles_login_and_case_insensitive_username(client):
    role_credentials = [
        ("nurse1", "nurse123", "/admission/cases"),
        ("Doctor1", "doctor123", "/doctor/my-patients"),
        ("manager1", "manager123", "/resources/capacity"),
        ("DIRECTOR1", "director123", "/analytics/dashboard"),
        (" admin1 ", "admin123", "/admin/thresholds"),
    ]
    for uname, pwd, expected_path in role_credentials:
        res = client.post(
            "/auth/login",
            data={"username": uname, "password": pwd},
            follow_redirects=False
        )
        assert res.status_code == 302
        assert expected_path in res.location
        res_dash = client.get(res.location)
        assert res_dash.status_code == 200
        client.get("/auth/logout")


