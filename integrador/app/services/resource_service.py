from datetime import datetime, timezone
from app.extensions import db
from app.models.resource_area import ResourceArea, AreaTypeConstants, AreaStateConstants
from app.models.equipment import Equipment, EquipmentTypeConstants, EquipmentStateConstants
from app.models.resource_status_history import ResourceStatusHistory, CaseResourceAssignment
from app.models.emergency_case import EmergencyCase
from app.models.alert import Alert, AlertTypeConstants, AlertSeverityConstants
from app.services.alert_service import create_alert
from app.services.audit_service import log_audit
from app.services.broadcast_service import broadcast_event
from app.services.news2_calculator import get_threshold_value

def get_capacity_summary():
    areas = ResourceArea.query.all()
    equipments = Equipment.query.all()
    saturation_threshold = get_threshold_value("area_saturation_threshold_percent", 85.0)

    area_summary = {}
    for atype in AreaTypeConstants.ALL_TYPES:
        matching = [a for a in areas if a.area_type == atype]
        total = len(matching)
        free = len([a for a in matching if a.state == AreaStateConstants.FREE])
        occupied = len([a for a in matching if a.state == AreaStateConstants.OCCUPIED])
        cleaning = len([a for a in matching if a.state == AreaStateConstants.CLEANING])
        maintenance = len([a for a in matching if a.state == AreaStateConstants.MAINTENANCE])
        reserved = len([a for a in matching if a.state == AreaStateConstants.RESERVED])

        pct = (occupied / total * 100.0) if total > 0 else 0.0
        is_saturated = (pct >= saturation_threshold)

        area_summary[atype] = {
            "type_code": atype,
            "label_es": AreaTypeConstants.LABELS_ES.get(atype, atype),
            "total": total,
            "free": free,
            "occupied": occupied,
            "cleaning": cleaning,
            "maintenance": maintenance,
            "reserved": reserved,
            "occupancy_percent": round(pct, 1),
            "is_saturated": is_saturated,
            "saturation_threshold": saturation_threshold,
            "items": [a.to_dict() for a in matching]
        }

    equipment_summary = {}
    for eq_type in EquipmentTypeConstants.ALL_TYPES:
        matching_eq = [e for e in equipments if e.equipment_type == eq_type]
        total_eq = len(matching_eq)
        available = len([e for e in matching_eq if e.state == EquipmentStateConstants.AVAILABLE])
        in_use = len([e for e in matching_eq if e.state == EquipmentStateConstants.IN_USE])
        out_of_service = len([e for e in matching_eq if e.state == EquipmentStateConstants.OUT_OF_SERVICE])
        maintenance_eq = len([e for e in matching_eq if e.state == EquipmentStateConstants.MAINTENANCE])

        equipment_summary[eq_type] = {
            "type_code": eq_type,
            "label_es": EquipmentTypeConstants.LABELS_ES.get(eq_type, eq_type),
            "total": total_eq,
            "available": available,
            "in_use": in_use,
            "out_of_service": out_of_service,
            "maintenance": maintenance_eq,
            "items": [e.to_dict() for e in matching_eq]
        }

    return {
        "areas": area_summary,
        "equipment": equipment_summary
    }

def update_resource_area_state(area_id, new_state, user_id=None, reason=None):
    if new_state not in AreaStateConstants.ALL_STATES:
        raise ValueError(f"Estado de area invalido: {new_state}")

    area = db.session.get(ResourceArea, area_id)
    if not area:
        raise ValueError("Area o cama no encontrada.")

    old_state = area.state
    area.state = new_state

    history_entry = ResourceStatusHistory(
        user_id=user_id,
        resource_area_id=area.id,
        old_state=old_state,
        new_state=new_state,
        reason=reason or f"Actualizacion de estado a {new_state}"
    )
    db.session.add(history_entry)
    db.session.commit()

    log_audit(
        action="resource_area_state_changed",
        entity_name="resource_area",
        entity_id=area.id,
        old_values={"state": old_state},
        new_values={"state": new_state},
        reason=reason or "Cambio de estado operativo de cama/area",
        user_id=user_id
    )

    broadcast_event("resource_area_changed", {
        "area_id": area.id,
        "code": area.code,
        "old_state": old_state,
        "new_state": new_state
    })

    return area

def update_equipment_state(equipment_id, new_state, user_id=None, reason=None):
    if new_state not in EquipmentStateConstants.ALL_STATES:
        raise ValueError(f"Estado de equipo invalido: {new_state}")

    eq = db.session.get(Equipment, equipment_id)
    if not eq:
        raise ValueError("Equipo no encontrado.")

    old_state = eq.state
    eq.state = new_state

    history_entry = ResourceStatusHistory(
        user_id=user_id,
        equipment_id=eq.id,
        old_state=old_state,
        new_state=new_state,
        reason=reason or f"Actualizacion de equipo a {new_state}"
    )
    db.session.add(history_entry)
    db.session.commit()

    log_audit(
        action="equipment_state_changed",
        entity_name="equipment",
        entity_id=eq.id,
        old_values={"state": old_state},
        new_values={"state": new_state},
        reason=reason or "Cambio de estado de equipamiento",
        user_id=user_id
    )

    if new_state == EquipmentStateConstants.OUT_OF_SERVICE:
        create_alert(
            alert_type=AlertTypeConstants.EQUIPMENT_DOWN,
            severity=AlertSeverityConstants.HIGH,
            message_es=f"Equipo critico fuera de servicio: {eq.code} ({eq.location_es}). Motivo: {reason or 'Falla tecnica'}"
        )

    broadcast_event("equipment_changed", {
        "equipment_id": eq.id,
        "code": eq.code,
        "old_state": old_state,
        "new_state": new_state
    })

    return eq

def allocate_resource_to_case(case_id, area_id=None, equipment_id=None):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        raise ValueError("Caso no encontrado.")

    if area_id:
        update_resource_area_state(area_id, AreaStateConstants.OCCUPIED, reason=f"Asignado a caso {case.case_number}")
    if equipment_id:
        update_equipment_state(equipment_id, EquipmentStateConstants.IN_USE, reason=f"Asignado a caso {case.case_number}")

    assignment = CaseResourceAssignment(
        case_id=case.id,
        resource_area_id=area_id,
        equipment_id=equipment_id,
        is_synthetic=True
    )
    db.session.add(assignment)
    db.session.commit()

    return assignment

def release_case_resources(case_id):
    active_assignments = CaseResourceAssignment.query.filter_by(case_id=case_id, ended_at=None).all()
    now_utc = datetime.now(timezone.utc)

    for a in active_assignments:
        a.ended_at = now_utc
        if a.resource_area_id:
            update_resource_area_state(a.resource_area_id, AreaStateConstants.CLEANING, reason=f"Liberado de caso {case_id} para desinfeccion")
        if a.equipment_id:
            update_equipment_state(a.equipment_id, EquipmentStateConstants.AVAILABLE, reason=f"Liberado de caso {case_id}")

    db.session.commit()

def check_critical_resource_availability(level, case_id=None):
    if level not in [1, 2]:
        return {"compatible_available": True, "free_beds_count": 99, "suggest_referral": False}

    target_types = [AreaTypeConstants.EMERGENCY_BED, AreaTypeConstants.ICU_BED] if level == 1 else [AreaTypeConstants.EMERGENCY_BED, AreaTypeConstants.OBSERVATION_BED]
    free_beds = ResourceArea.query.filter(
        ResourceArea.area_type.in_(target_types),
        ResourceArea.state == AreaStateConstants.FREE
    ).all()

    if len(free_beds) == 0:
        msg = f"ALERTA CRITICA: Sin cama compatible libre para paciente Nivel {level}. Se sugiere gestionar derivacion inmediata."
        if case_id:
            create_alert(
                alert_type=AlertTypeConstants.NO_RESOURCE,
                severity=AlertSeverityConstants.CRITICAL,
                message_es=msg,
                case_id=case_id
            )
        return {
            "compatible_available": False,
            "free_beds_count": 0,
            "suggest_referral": True,
            "message_es": msg,
            "free_beds": []
        }

    return {
        "compatible_available": True,
        "free_beds_count": len(free_beds),
        "suggest_referral": False,
        "message_es": f"{len(free_beds)} camas compatibles disponibles.",
        "free_beds": [b.to_dict() for b in free_beds]
    }

