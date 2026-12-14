
from flask import render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app.blueprints.auth import auth_bp
from app.services.auth_service import authenticate_user
from app.services.audit_service import log_audit

def get_home_endpoint_for_role(role):
    role_redirects = {
        "nurse": "admission.list_cases",
        "doctor": "doctor.my_patients",
        "area_manager": "resources.capacity_board",
        "director": "analytics.director_dashboard",
        "admin": "admin.manage_thresholds"
    }
    return role_redirects.get(role, "board.index")

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(get_home_endpoint_for_role(current_user.role)))

    if request.method == "POST":
        if request.is_json:
            data = request.get_json() or {}
            username = data.get("username", "").strip()
            password = data.get("password", "")
        else:
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

        user = authenticate_user(username, password)
        if user:
            login_user(user, remember=True)
            log_audit(
                action="login_success",
                entity_name="users",
                entity_id=user.id,
                reason="Inicio de sesion exitoso",
                user_id=user.id
            )
            if request.is_json:
                return jsonify({
                    "status": "success",
                    "message": "Inicio de sesion correcto.",
                    "user": user.to_dict()
                }), 200
            next_page = (request.args.get("next") or "").strip()
            if next_page and next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)
            return redirect(url_for(get_home_endpoint_for_role(user.role)))

        log_audit(
            action="login_failure",
            entity_name="users",
            reason=f"Intento fallido para usuario: {username}"
        )
        if request.is_json:
            return jsonify({
                "status": "error",
                "message": "Credenciales incorrectas o usuario inactivo."
            }), 401

        flash("Credenciales incorrectas o usuario inactivo.", "danger")

    return render_template("auth/login.html")

@auth_bp.route("/logout", methods=["GET", "POST"])
def logout():
    if current_user.is_authenticated:
        uid = current_user.id
        uname = current_user.username
        logout_user()
        log_audit(
            action="logout",
            entity_name="users",
            entity_id=uid,
            reason=f"Cierre de sesion del usuario: {uname}",
            user_id=uid
        )

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({"status": "success", "message": "Sesion cerrada correctamente."}), 200

    flash("Ha cerrado sesion correctamente.", "info")
    return redirect(url_for("auth.login"))

@auth_bp.route("/me", methods=["GET"])
@login_required
def me():
    return jsonify({
        "status": "success",
        "user": current_user.to_dict()
    }), 200

@auth_bp.route("/status", methods=["GET"])
def status():
    if current_user.is_authenticated:
        return jsonify({
            "authenticated": True,
            "user": current_user.to_dict()
        }), 200
    return jsonify({
        "authenticated": False,
        "user": None
    }), 200
