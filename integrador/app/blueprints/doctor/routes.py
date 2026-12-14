from datetime import datetime, timezone
from flask import render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from app.blueprints.doctor import doctor_bp
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import VitalMeasurement
from app.models.assignment import Assignment
from app.models.alert import Alert
from app.models.user import RoleConstants
from app.services.auth_service import role_required
from app.services.simulator_service import simulate_monitor_tick
from app.services.audit_service import log_audit
from app.services.broadcast_service import broadcast_event
from app.extensions import db

@doctor_bp.route("/my-patients", methods=["GET"])
@login_required
@role_required(RoleConstants.DOCTOR, RoleConstants.ADMIN)
def my_patients():
    assigned_active = Assignment.query.filter_by(
        doctor_id=current_user.id,
        released_at=None
    ).all()
    assigned_case_ids = [a.case_id for a in assigned_active]

    my_cases = EmergencyCase.query.filter(
        EmergencyCase.id.in_(assigned_case_ids),
        EmergencyCase.status.in_([
            CaseStatusConstants.TRIAGED,
            CaseStatusConstants.IN_CARE,
            CaseStatusConstants.OBSERVATION,
        ])
    ).order_by(EmergencyCase.current_level.asc(), EmergencyCase.arrived_at.asc()).all() if assigned_case_ids else []

    unassigned_triaged = EmergencyCase.query.filter(
        EmergencyCase.status == CaseStatusConstants.TRIAGED,
        ~EmergencyCase.id.in_(assigned_case_ids if assigned_case_ids else [-1])
    ).order_by(EmergencyCase.current_level.asc(), EmergencyCase.arrived_at.asc()).all()

    direct_filter = (Alert.target_doctor_id == current_user.id)
    if assigned_case_ids:
        direct_filter = db.or_(direct_filter, Alert.case_id.in_(assigned_case_ids))

    direct_alerts = Alert.query.filter(
        Alert.is_resolved == False,
        direct_filter
    ).order_by(Alert.created_at.desc()).limit(15).all()

    alerts = Alert.query.filter_by(is_resolved=False).order_by(Alert.created_at.desc()).limit(10).all()

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({
            "status": "success",
            "my_cases": [c.to_dict() for c in my_cases],
            "unassigned_triaged": [c.to_dict() for c in unassigned_triaged],
            "direct_alerts": [a.to_dict() for a in direct_alerts]
        }), 200

    return render_template(
        "doctor/my_patients.html",
        my_cases=my_cases,
        unassigned_triaged=unassigned_triaged,
        direct_alerts=direct_alerts,
        alerts=alerts
    )


@doctor_bp.route("/api/my-alerts", methods=["GET"])
@login_required
@role_required(RoleConstants.DOCTOR, RoleConstants.ADMIN)
def api_my_alerts():
    if current_user.role == RoleConstants.ADMIN:
        items = Alert.query.filter_by(is_resolved=False).order_by(Alert.created_at.desc()).limit(15).all()
    else:
        assigned_ids = [
            a.case_id for a in Assignment.query.filter_by(doctor_id=current_user.id, released_at=None).all()
        ]
        cond = (Alert.target_doctor_id == current_user.id)
        if assigned_ids:
            cond = db.or_(cond, Alert.case_id.in_(assigned_ids))
        items = Alert.query.filter(Alert.is_resolved == False, cond).order_by(Alert.created_at.desc()).limit(15).all()

    return jsonify({
        "status": "success",
        "count": len(items),
        "alerts": [a.to_dict() for a in items]
    }), 200


@doctor_bp.route("/api/acknowledge-alert/<int:alert_id>", methods=["POST"])
@login_required
@role_required(RoleConstants.DOCTOR, RoleConstants.ADMIN)
def api_doctor_ack_alert(alert_id):
    from app.services.alert_service import acknowledge_alert
    try:
        alert = acknowledge_alert(alert_id, current_user.id)
        return jsonify({"status": "success", "alert": alert.to_dict()}), 200
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 404

@doctor_bp.route("/claim-case/<int:case_id>", methods=["POST"])
@login_required
@role_required(RoleConstants.DOCTOR, RoleConstants.ADMIN)
def claim_case(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        if request.is_json:
            return jsonify({"status": "error", "message": "Caso no encontrado."}), 404
        flash("Caso no encontrado.", "danger")
        return redirect(url_for("doctor.my_patients"))

    Assignment.query.filter_by(case_id=case.id, released_at=None).update(
        {"released_at": datetime.now(timezone.utc)}
    )

    assignment = Assignment(
        case_id=case.id,
        doctor_id=current_user.id,
        is_synthetic=True
    )
    case.status = CaseStatusConstants.IN_CARE
    case.attended_at = datetime.now(timezone.utc)
    db.session.add(assignment)
    db.session.commit()

    log_audit(
        action="case_claimed_by_doctor",
        entity_name="assignment",
        entity_id=assignment.id,
        new_values={"case_id": case.id, "doctor_id": current_user.id},
        reason="Medico toma el caso para atencion clinica",
        user_id=current_user.id
    )

    broadcast_event("case_claimed", {
        "case_id": case.id,
        "doctor_name": current_user.full_name,
        "status": case.status
    })

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({
            "status": "success",
            "message": f"Caso asignado al Dr. {current_user.full_name}",
            "assignment": assignment.to_dict()
        }), 200

    flash(f"Ha tomado el caso {case.case_number}.", "success")
    return redirect(url_for("doctor.clinical_view", case_id=case.id))

@doctor_bp.route("/case/<int:case_id>/clinical", methods=["GET"])
@login_required
@role_required(RoleConstants.DOCTOR, RoleConstants.ADMIN)
def clinical_view(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        flash("Caso no encontrado.", "danger")
        return redirect(url_for("doctor.my_patients"))

    vitals = case.vitals.order_by(VitalMeasurement.measured_at.asc()).all()
    alerts = case.alerts.order_by(Alert.created_at.desc()).all()

    return render_template(
        "doctor/clinical_view.html",
        case=case,
        vitals=vitals,
        alerts=alerts,
        statuses=CaseStatusConstants.ALL_STATUSES,
        status_labels=CaseStatusConstants.STATUS_LABELS_ES
    )

@doctor_bp.route("/case/<int:case_id>/update-status", methods=["POST"])
@login_required
@role_required(RoleConstants.DOCTOR, RoleConstants.ADMIN)
def update_case_status(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        return jsonify({"status": "error", "message": "Caso no encontrado."}), 404

    data = request.get_json() if request.is_json else request.form
    new_status = data.get("status")
    closure_reason = data.get("closure_reason")
    referral_destination = data.get("referral_destination")
    referral_reason = data.get("referral_reason")

    if new_status not in CaseStatusConstants.ALL_STATUSES:
        return jsonify({"status": "error", "message": "Estado clinico invalido."}), 400

    old_status = case.status
    case.status = new_status

    if new_status == CaseStatusConstants.REFERRED:
        case.referral_destination = referral_destination or "Hospital del Norte (2do Nivel)"
        case.referral_reason = referral_reason or "Carencia de UTI/Quirófano en 1er nivel - Ley 1152"
        case.closure_reason = f"Derivado a {case.referral_destination}: {case.referral_reason}"
        from app.models.equipment import Equipment, EquipmentTypeConstants, EquipmentStateConstants
        from app.services.resource_service import update_equipment_state
        amb = Equipment.query.filter_by(code="AMB-01").first()
        if amb:
            update_equipment_state(amb.id, EquipmentStateConstants.IN_USE, user_id=current_user.id, reason=f"Despacho ambulancia traslado caso {case.case_number}")
    elif new_status in [CaseStatusConstants.DISCHARGED, CaseStatusConstants.ADMITTED]:
        case.closure_reason = closure_reason or "Egreso clinico determinado por medico tratante"

    if new_status in [CaseStatusConstants.DISCHARGED, CaseStatusConstants.ADMITTED, CaseStatusConstants.REFERRED]:
        case.closed_at = datetime.now(timezone.utc)
        Assignment.query.filter_by(case_id=case.id, released_at=None).update(
            {"released_at": datetime.now(timezone.utc)}
        )
        from app.services.resource_service import release_case_resources
        release_case_resources(case.id)

    db.session.commit()

    log_audit(
        action="case_status_updated",
        entity_name="emergency_case",
        entity_id=case.id,
        old_values={"status": old_status},
        new_values={"status": new_status, "closure_reason": case.closure_reason},
        reason=closure_reason or f"Cambio de estado clinico a {new_status}",
        user_id=current_user.id
    )

    broadcast_event("case_status_changed", {
        "case_id": case.id,
        "old_status": old_status,
        "new_status": new_status
    })

    if request.is_json:
        return jsonify({
            "status": "success",
            "message": f"Estado actualizado a {new_status}",
            "case": case.to_dict()
        }), 200

    flash(f"Estado del caso actualizado a {CaseStatusConstants.STATUS_LABELS_ES.get(new_status, new_status)}.", "success")
    return redirect(url_for("doctor.clinical_view", case_id=case.id))

@doctor_bp.route("/simulate-monitor/<int:case_id>", methods=["POST"])
@login_required
@role_required(RoleConstants.DOCTOR, RoleConstants.NURSE, RoleConstants.ADMIN)
def trigger_monitor_tick(case_id):
    data = request.get_json() or {}
    deteriorate = bool(data.get("deteriorate", False))

    try:
        meas = simulate_monitor_tick(case_id, deteriorate=deteriorate)
        return jsonify({
            "status": "success",
            "measurement": meas.to_dict(),
            "deteriorated": deteriorate
        }), 201
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 404

@doctor_bp.route("/case/<int:case_id>/referral-sheet", methods=["GET"])
@login_required
def referral_sheet(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        flash("Caso no encontrado.", "danger")
        return redirect(url_for("doctor.my_patients"))
    latest_vital = case.vitals.order_by(db.desc("measured_at")).first()
    return render_template("doctor/referral_sheet.html", case=case, latest_vital=latest_vital)
