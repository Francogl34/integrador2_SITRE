from flask import render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from app.blueprints.resources import resources_bp
from app.models.user import RoleConstants
from app.models.resource_area import ResourceArea, AreaStateConstants
from app.models.equipment import Equipment, EquipmentStateConstants
from app.services.auth_service import role_required
from app.services.resource_service import (
    get_capacity_summary,
    update_resource_area_state,
    update_equipment_state,
    check_critical_resource_availability
)

@resources_bp.route("/capacity", methods=["GET"])
@login_required
def capacity_board():
    summary = get_capacity_summary()
    can_edit = current_user.has_any_role(RoleConstants.AREA_MANAGER, RoleConstants.ADMIN)

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({
            "status": "success",
            "summary": summary,
            "can_edit": can_edit
        }), 200

    return render_template(
        "resources/capacity_board.html",
        summary=summary,
        can_edit=can_edit,
        area_states=AreaStateConstants.ALL_STATES,
        area_state_labels=AreaStateConstants.LABELS_ES,
        equipment_states=EquipmentStateConstants.ALL_STATES,
        equipment_state_labels=EquipmentStateConstants.LABELS_ES
    )

@resources_bp.route("/api/summary", methods=["GET"])
@login_required
def api_summary():
    summary = get_capacity_summary()
    return jsonify({
        "status": "success",
        "data": summary
    }), 200

@resources_bp.route("/api/area/<int:area_id>/state", methods=["POST"])
@login_required
@role_required(RoleConstants.AREA_MANAGER, RoleConstants.ADMIN)
def change_area_state(area_id):
    data = request.get_json() if request.is_json else request.form
    new_state = data.get("state")
    reason = data.get("reason")

    try:
        updated = update_resource_area_state(
            area_id=area_id,
            new_state=new_state,
            user_id=current_user.id,
            reason=reason
        )

        if request.is_json:
            return jsonify({
                "status": "success",
                "message": f"Cama/Area {updated.code} actualizada a {new_state}",
                "area": updated.to_dict()
            }), 200

        flash(f"Estado de {updated.code} actualizado a {AreaStateConstants.LABELS_ES.get(new_state, new_state)}.", "success")
        return redirect(url_for("resources.capacity_board"))

    except ValueError as e:
        if request.is_json:
            return jsonify({"status": "error", "message": str(e)}), 400
        flash(str(e), "danger")
        return redirect(url_for("resources.capacity_board"))

@resources_bp.route("/api/equipment/<int:equipment_id>/state", methods=["POST"])
@login_required
@role_required(RoleConstants.AREA_MANAGER, RoleConstants.ADMIN)
def change_equipment_state(equipment_id):
    data = request.get_json() if request.is_json else request.form
    new_state = data.get("state")
    reason = data.get("reason")

    try:
        updated = update_equipment_state(
            equipment_id=equipment_id,
            new_state=new_state,
            user_id=current_user.id,
            reason=reason
        )

        if request.is_json:
            return jsonify({
                "status": "success",
                "message": f"Equipo {updated.code} actualizado a {new_state}",
                "equipment": updated.to_dict()
            }), 200

        flash(f"Equipo {updated.code} actualizado a {EquipmentStateConstants.LABELS_ES.get(new_state, new_state)}.", "success")
        return redirect(url_for("resources.capacity_board"))

    except ValueError as e:
        if request.is_json:
            return jsonify({"status": "error", "message": str(e)}), 400
        flash(str(e), "danger")
        return redirect(url_for("resources.capacity_board"))

@resources_bp.route("/api/compatible/<int:level>", methods=["GET"])
@login_required
def get_compatible_resources(level):
    res = check_critical_resource_availability(level)
    return jsonify({
        "status": "success",
        "data": res
    }), 200

