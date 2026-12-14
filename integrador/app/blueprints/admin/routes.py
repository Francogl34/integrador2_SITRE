from flask import render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from app.blueprints.admin import admin_bp
from app.models.user import User, RoleConstants
from app.models.config_threshold import ConfigThreshold
from app.models.audit_log import AuditLog
from app.services.auth_service import role_required, create_user
from app.services.audit_service import log_audit
from app.extensions import db

@admin_bp.route("/thresholds", methods=["GET", "POST"])
@login_required
@role_required(RoleConstants.ADMIN)
def manage_thresholds():
    if request.method == "POST":
        data = request.get_json() if request.is_json else request.form
        threshold_id = data.get("threshold_id")
        new_val = data.get("value_numeric")
        new_text = data.get("value_text")

        threshold = db.session.get(ConfigThreshold, int(threshold_id))
        if not threshold:
            if request.is_json:
                return jsonify({"status": "error", "message": "Umbral no encontrado."}), 404
            flash("Umbral no encontrado.", "danger")
            return redirect(url_for("admin.manage_thresholds"))

        old_values = threshold.to_dict()
        if new_val is not None and str(new_val).strip() != "":
            threshold.value_numeric = float(new_val)
        if new_text is not None:
            threshold.value_text = str(new_text).strip()

        db.session.commit()

        log_audit(
            action="threshold_updated",
            entity_name="config_threshold",
            entity_id=threshold.id,
            old_values=old_values,
            new_values=threshold.to_dict(),
            reason=f"Modificacion de umbral {threshold.config_key} por administrador",
            user_id=current_user.id
        )

        if request.is_json:
            return jsonify({
                "status": "success",
                "message": f"Umbral {threshold.config_key} actualizado.",
                "threshold": threshold.to_dict()
            }), 200

        flash(f"Umbral '{threshold.description_es}' actualizado correctamente.", "success")
        return redirect(url_for("admin.manage_thresholds"))

    thresholds = ConfigThreshold.query.order_by(ConfigThreshold.category.asc(), ConfigThreshold.config_key.asc()).all()

    grouped = {}
    for t in thresholds:
        if t.category not in grouped:
            grouped[t.category] = []
        grouped[t.category].append(t)

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({
            "status": "success",
            "thresholds": [t.to_dict() for t in thresholds]
        }), 200

    return render_template("admin/thresholds.html", grouped_thresholds=grouped)

@admin_bp.route("/users", methods=["GET", "POST"])
@login_required
@role_required(RoleConstants.ADMIN)
def manage_users():
    if request.method == "POST":
        data = request.get_json() if request.is_json else request.form
        username = data.get("username", "").strip()
        password = data.get("password", "")
        full_name = data.get("full_name", "").strip()
        role = data.get("role", RoleConstants.NURSE)
        specialty = (data.get("specialty") or "").strip()
        custom_specialty = (data.get("custom_specialty") or "").strip()
        if specialty == "otra" and custom_specialty:
            specialty = custom_specialty
        elif specialty == "otra":
            specialty = ""

        try:
            user = create_user(username, password, full_name, role)
            if specialty:
                user.specialty = specialty
                db.session.commit()
            if request.is_json:
                return jsonify({"status": "success", "user": user.to_dict()}), 201
            flash(f"Personal '{user.full_name}' ({user.username}) registrado exitosamente.", "success")
            return redirect(url_for("admin.manage_users"))
        except ValueError as e:
            if request.is_json:
                return jsonify({"status": "error", "message": str(e)}), 400
            flash(str(e), "danger")

    users = User.query.order_by(User.id.asc()).all()
    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({"status": "success", "users": [u.to_dict() for u in users]}), 200

    return render_template("admin/users.html", users=users, roles=RoleConstants.ALL_ROLES)

@admin_bp.route("/audit", methods=["GET"])
@login_required
@role_required(RoleConstants.ADMIN)
def view_audit_log():
    limit = int(request.args.get("limit", 100))
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(limit).all()

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({"status": "success", "logs": [l.to_dict() for l in logs]}), 200

    return render_template("admin/audit.html", logs=logs)

