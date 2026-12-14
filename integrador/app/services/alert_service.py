from datetime import datetime, timezone
from app.extensions import db
from app.models.alert import Alert, AlertTypeConstants, AlertSeverityConstants
from app.services.broadcast_service import broadcast_event
from app.services.audit_service import log_audit

def create_alert(alert_type, message_es, case_id=None, severity=AlertSeverityConstants.HIGH, target_doctor_id=None):
    if alert_type not in AlertTypeConstants.ALL_TYPES:
        raise ValueError(f"Tipo de alerta invalido: {alert_type}")
    if severity not in AlertSeverityConstants.ALL_SEVERITIES:
        raise ValueError(f"Severidad de alerta invalida: {severity}")

    alert = Alert(
        case_id=case_id,
        alert_type=alert_type,
        severity=severity,
        message_es=message_es,
        target_doctor_id=target_doctor_id,
        is_synthetic=True
    )
    db.session.add(alert)
    db.session.commit()

    payload = alert.to_dict()
    broadcast_event("new_alert", payload)

    return alert

def acknowledge_alert(alert_id, user_id):
    alert = db.session.get(Alert, alert_id)
    if not alert:
        raise ValueError("Alerta no encontrada.")

    alert.acknowledged_by = user_id
    alert.acknowledged_at = datetime.now(timezone.utc)
    alert.is_resolved = True
    db.session.commit()

    log_audit(
        action="alert_acknowledged",
        entity_name="alert",
        entity_id=alert.id,
        reason=f"Alerta reconocida y resuelta por usuario {user_id}",
        user_id=user_id
    )

    broadcast_event("alert_resolved", {"alert_id": alert.id})
    return alert

def get_active_alerts():
    return Alert.query.filter_by(is_resolved=False).order_by(Alert.created_at.desc()).all()

