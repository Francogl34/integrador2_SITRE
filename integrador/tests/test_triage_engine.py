import pytest
from app.services.news2_calculator import (
    score_respiratory_rate,
    score_spo2,
    score_oxygen,
    score_systolic_bp,
    score_heart_rate,
    score_consciousness,
    score_temperature,
    calculate_news2
)
from app.services.admission_service import register_patient, create_case_for_patient, record_vitals, assign_case_red_flags
from app.services.triage_engine import (
    evaluate_layer1_rules,
    compute_triage_suggestion,
    confirm_triage_assessment,
    get_target_time_minutes
)
from app.models.red_flag import RedFlag
from app.models.audit_log import AuditLog
from tests.conftest import login_client

def test_news2_respiratory_rate_boundaries():
    assert score_respiratory_rate(8) == 3
    assert score_respiratory_rate(9) == 1
    assert score_respiratory_rate(11) == 1
    assert score_respiratory_rate(12) == 0
    assert score_respiratory_rate(20) == 0
    assert score_respiratory_rate(21) == 2
    assert score_respiratory_rate(24) == 2
    assert score_respiratory_rate(25) == 3

def test_news2_spo2_boundaries():
    assert score_spo2(91) == 3
    assert score_spo2(92) == 2
    assert score_spo2(93) == 2
    assert score_spo2(94) == 1
    assert score_spo2(95) == 1
    assert score_spo2(96) == 0
    assert score_spo2(99) == 0

def test_news2_oxygen_boundaries():
    assert score_oxygen(True) == 2
    assert score_oxygen(False) == 0

def test_news2_systolic_bp_boundaries():
    assert score_systolic_bp(90) == 3
    assert score_systolic_bp(91) == 2
    assert score_systolic_bp(100) == 2
    assert score_systolic_bp(101) == 1
    assert score_systolic_bp(110) == 1
    assert score_systolic_bp(111) == 0
    assert score_systolic_bp(219) == 0
    assert score_systolic_bp(220) == 3

def test_news2_heart_rate_boundaries():
    assert score_heart_rate(40) == 3
    assert score_heart_rate(41) == 1
    assert score_heart_rate(50) == 1
    assert score_heart_rate(51) == 0
    assert score_heart_rate(90) == 0
    assert score_heart_rate(91) == 1
    assert score_heart_rate(110) == 1
    assert score_heart_rate(111) == 2
    assert score_heart_rate(130) == 2
    assert score_heart_rate(131) == 3

def test_news2_consciousness_boundaries():
    assert score_consciousness("alert") == 0
    assert score_consciousness("voice") == 3
    assert score_consciousness("pain") == 3
    assert score_consciousness("unresponsive") == 3
    assert score_consciousness("confusion") == 3

def test_news2_temperature_boundaries():
    assert score_temperature(35.0) == 3
    assert score_temperature(35.1) == 1
    assert score_temperature(36.0) == 1
    assert score_temperature(36.1) == 0
    assert score_temperature(38.0) == 0
    assert score_temperature(38.1) == 1
    assert score_temperature(39.0) == 1
    assert score_temperature(39.1) == 2

def test_news2_level_mappings():
    res_normal = calculate_news2(
        heart_rate=72, respiratory_rate=16, spo2=98, systolic_bp=120,
        temperature=36.8, consciousness="alert", on_oxygen=False
    )
    assert res_normal["total_score"] == 0
    assert res_normal["news2_level"] == 5

    res_l4 = calculate_news2(
        heart_rate=95, respiratory_rate=16, spo2=98, systolic_bp=120,
        temperature=36.8, consciousness="alert", on_oxygen=False
    )
    assert res_l4["total_score"] == 1
    assert res_l4["news2_level"] == 4

    res_single_three = calculate_news2(
        heart_rate=38, respiratory_rate=16, spo2=98, systolic_bp=120,
        temperature=36.8, consciousness="alert", on_oxygen=False
    )
    assert res_single_three["has_extreme_parameter"] is True
    assert res_single_three["news2_level"] == 2

    res_high = calculate_news2(
        heart_rate=135, respiratory_rate=26, spo2=89, systolic_bp=85,
        temperature=39.5, consciousness="confusion", on_oxygen=True
    )
    assert res_high["total_score"] >= 7
    assert res_high["news2_level"] == 1

def test_vital_risk_layer1_rules(app):
    with app.app_context():
        from scripts.seed_database import seed_red_flags
        seed_red_flags()

        p = register_patient(age=55, gender="Masculino", first_name="Juan", last_name="Mamani")
        case = create_case_for_patient(p.id)

        vm_extreme = record_vitals(
            case_id=case.id,
            heart_rate=35,
            respiratory_rate=16,
            spo2=98,
            systolic_bp=120,
            temperature=36.8
        )
        lvl, reason = evaluate_layer1_rules(case, vm_extreme)
        assert lvl == 1
        assert "Bradicardia extrema" in reason

        rf = RedFlag.query.first()
        assign_case_red_flags(case.id, [rf.id])
        lvl_rf, reason_rf = evaluate_layer1_rules(case, vm_extreme)
        assert lvl_rf == 1
        assert "Banderas rojas" in reason_rf

def test_ml_safety_rule_never_downgrades(app):
    with app.app_context():
        p = register_patient(age=60, gender="Femenino", first_name="Clara", last_name="Flores")
        case = create_case_for_patient(p.id)

        record_vitals(
            case_id=case.id,
            heart_rate=135,
            respiratory_rate=26,
            spo2=88,
            systolic_bp=85,
            temperature=39.5,
            consciousness="pain",
            on_oxygen=True
        )

        suggestion = compute_triage_suggestion(case.id)
        assert suggestion["rules_level"] == 1 or suggestion["news2_level"] == 1
        assert suggestion["suggested_level"] == 1

def test_triage_confirmation_and_override_audit(app, client):
    login_client(client, "nurse1", "nurse123")

    with app.app_context():
        p = register_patient(age=42, gender="Masculino", first_name="Santos", last_name="Choque")
        case = create_case_for_patient(p.id)
        record_vitals(
            case_id=case.id,
            heart_rate=80,
            respiratory_rate=16,
            spo2=98,
            systolic_bp=120,
            temperature=36.8,
            consciousness="alert",
            on_oxygen=False
        )
        case_id = case.id

    res_get = client.get(f"/triage/case/{case_id}/evaluate", headers={"Accept": "application/json"})
    assert res_get.status_code == 200
    sug = res_get.get_json()["suggestion"]
    assert sug["suggested_level"] in [4, 5]

    res_bad_override = client.post(f"/triage/case/{case_id}/evaluate", json={
        "final_level": 2,
        "override_reason": ""
    })
    assert res_bad_override.status_code == 400

    res_good_override = client.post(f"/triage/case/{case_id}/evaluate", json={
        "final_level": 2,
        "override_reason": "Paciente refiere dolor toracico opresivo de 30 min con antecedentes de cardiopatia"
    })
    assert res_good_override.status_code == 200
    data = res_good_override.get_json()
    assert data["assessment"]["final_level"] == 2
    assert data["assessment"]["is_overridden"] is True

    with app.app_context():
        audit = AuditLog.query.filter_by(action="triage_overridden").order_by(AuditLog.id.desc()).first()
        assert audit is not None
        assert "dolor toracico opresivo" in audit.reason
