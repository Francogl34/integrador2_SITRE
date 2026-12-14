from app.models.resource_area import ResourceArea, AreaTypeConstants, AreaStateConstants
from app.models.equipment import Equipment, EquipmentTypeConstants, EquipmentStateConstants
from app.models.resource_status_history import ResourceStatusHistory, CaseResourceAssignment
from app.models.alert import Alert, AlertTypeConstants
from app.services.admission_service import register_patient, create_case_for_patient
from app.services.resource_service import (
    get_capacity_summary,
    update_resource_area_state,
    update_equipment_state,
    allocate_resource_to_case,
    release_case_resources,
    check_critical_resource_availability
)
from tests.conftest import login_client

def test_initial_capacity_counts(app):
    with app.app_context():
        summary = get_capacity_summary()
        areas = summary["areas"]
        assert areas[AreaTypeConstants.EMERGENCY_BED]["total"] == 10
        assert areas[AreaTypeConstants.ICU_BED]["total"] == 8
        assert areas[AreaTypeConstants.OPERATING_ROOM]["total"] == 4

        eqs = summary["equipment"]
        total_equipment = sum(data["total"] for data in eqs.values())
        assert total_equipment == 30

def test_area_state_change_and_history(app):
    with app.app_context():
        bed = ResourceArea.query.filter_by(area_type=AreaTypeConstants.ICU_BED).first()
        initial_state = bed.state

        update_resource_area_state(bed.id, AreaStateConstants.OCCUPIED, reason="Ingreso paciente critico")
        assert bed.state == AreaStateConstants.OCCUPIED

        hist = ResourceStatusHistory.query.filter_by(resource_area_id=bed.id).first()
        assert hist is not None
        assert hist.old_state == initial_state
        assert hist.new_state == AreaStateConstants.OCCUPIED

def test_equipment_out_of_service_alert(app):
    with app.app_context():
        ventilator = Equipment.query.filter_by(equipment_type=EquipmentTypeConstants.VENTILATOR).first()
        update_equipment_state(
            ventilator.id,
            EquipmentStateConstants.OUT_OF_SERVICE,
            reason="Falla en sensor de presion y valvula espiratoria"
        )
        assert ventilator.state == EquipmentStateConstants.OUT_OF_SERVICE

        alert = Alert.query.filter_by(alert_type=AlertTypeConstants.EQUIPMENT_DOWN).order_by(Alert.id.desc()).first()
        assert alert is not None
        assert ventilator.code in alert.message_es

def test_critical_resource_saturation_and_referral(app):
    with app.app_context():
        ResourceArea.query.filter(
            ResourceArea.area_type.in_([AreaTypeConstants.EMERGENCY_BED, AreaTypeConstants.ICU_BED])
        ).update({"state": AreaStateConstants.OCCUPIED})
        from app.extensions import db
        db.session.commit()

        p = register_patient(age=68, gender="Masculino", first_name="Zenon", last_name="Mamani")
        case = create_case_for_patient(p.id)

        res = check_critical_resource_availability(level=1, case_id=case.id)
        assert res["compatible_available"] is False
        assert res["suggest_referral"] is True
        assert "derivacion" in res["message_es"].lower()

        alert = Alert.query.filter_by(case_id=case.id, alert_type=AlertTypeConstants.NO_RESOURCE).first()
        assert alert is not None

def test_rbac_capacity_management(client, app):
    with app.app_context():
        bed = ResourceArea.query.first()
        bed_id = bed.id

    login_client(client, "nurse1", "nurse123")
    res_nurse = client.post(f"/resources/api/area/{bed_id}/state", json={"state": "occupied"})
    assert res_nurse.status_code == 403

    client.post("/auth/logout")
    login_client(client, "doctor1", "doctor123")
    res_doc = client.post(f"/resources/api/area/{bed_id}/state", json={"state": "occupied"})
    assert res_doc.status_code == 403

    client.post("/auth/logout")
    login_client(client, "manager1", "manager123")
    res_mgr = client.post(f"/resources/api/area/{bed_id}/state", json={"state": "cleaning"})
    assert res_mgr.status_code == 200
    assert res_mgr.get_json()["area"]["state"] == "cleaning"

def test_resource_allocation_and_release(app):
    with app.app_context():
        p = register_patient(age=50, gender="Femenino", first_name="Eliana", last_name="Maldonado")
        case = create_case_for_patient(p.id)

        bed = ResourceArea.query.filter_by(state=AreaStateConstants.FREE).first()
        eq = Equipment.query.filter_by(state=EquipmentStateConstants.AVAILABLE).first()

        assign = allocate_resource_to_case(case.id, area_id=bed.id, equipment_id=eq.id)
        assert assign.id is not None
        assert bed.state == AreaStateConstants.OCCUPIED
        assert eq.state == EquipmentStateConstants.IN_USE

        release_case_resources(case.id)
        assert assign.ended_at is not None
        assert bed.state == AreaStateConstants.CLEANING
        assert eq.state == EquipmentStateConstants.AVAILABLE

