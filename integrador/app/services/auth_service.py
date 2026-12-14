from functools import wraps
from flask import abort, jsonify, request, redirect, url_for
from flask_login import current_user
from app.extensions import db
from app.models.user import User, RoleConstants
from app.services.audit_service import log_audit

def role_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                if request.is_json or request.path.startswith("/api/"):
                    return jsonify({"error": "No autenticado", "message": "Debe iniciar sesion."}), 401
                return redirect(url_for("auth.login", next=request.url))

            if not current_user.has_any_role(*allowed_roles):
                if request.is_json or request.path.startswith("/api/"):
                    return jsonify({
                        "error": "Acceso denegado",
                        "message": "No tiene los permisos requeridos para esta operacion."
                    }), 403
                abort(403)

            return fn(*args, **kwargs)
        return wrapper
    return decorator

def authenticate_user(username, password):
    clean_username = (username or "").strip()
    if not clean_username:
        return None
    user = User.query.filter_by(username=clean_username).first()
    if not user:
        user = User.query.filter(db.func.lower(User.username) == clean_username.lower()).first()
    if user and user.is_active and user.check_password(password):
        return user
    return None

def create_user(username, password, full_name, role=RoleConstants.NURSE, is_active=True):
    if role not in RoleConstants.ALL_ROLES:
        raise ValueError(f"Rol invalido: {role}")

    existing = User.query.filter_by(username=username).first()
    if existing:
        raise ValueError(f"El usuario '{username}' ya existe.")

    user = User(
        username=username,
        full_name=full_name,
        role=role,
        is_active=is_active
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    log_audit(
        action="user_created",
        entity_name="users",
        entity_id=user.id,
        new_values={"username": username, "role": role, "full_name": full_name},
        reason="Creacion de usuario en el sistema"
    )
    return user

