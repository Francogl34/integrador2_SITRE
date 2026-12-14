from flask import request, has_request_context
from flask_login import current_user
from app.extensions import db
from app.models.audit_log import AuditLog

def log_audit(action, entity_name, entity_id=None, old_values=None, new_values=None, reason=None, user_id=None, ip_address=None):
    resolved_user_id = user_id
    resolved_ip = ip_address

    if has_request_context():
        if resolved_user_id is None and current_user and current_user.is_authenticated:
            resolved_user_id = current_user.id
        if resolved_ip is None:
            resolved_ip = request.headers.get("X-Forwarded-For", request.remote_addr)

    log_entry = AuditLog(
        user_id=resolved_user_id,
        action=action,
        entity_name=entity_name,
        entity_id=entity_id,
        old_values=old_values,
        new_values=new_values,
        ip_address=resolved_ip,
        reason=reason
    )
    db.session.add(log_entry)
    db.session.commit()
    return log_entry

