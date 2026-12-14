from datetime import datetime, timezone
from app.extensions import db

class AlertTypeConstants:
    DETERIORATION = "deterioration"
    WAIT_EXCEEDED = "wait_exceeded"
    RED_FLAG = "red_flag"
    NO_RESOURCE = "no_resource"
    SATURATION = "saturation"
    EQUIPMENT_DOWN = "equipment_down"
    SPECIALIST_DISPATCH = "specialist_dispatch"

    ALL_TYPES = [
        DETERIORATION,
        WAIT_EXCEEDED,
        RED_FLAG,
        NO_RESOURCE,
        SATURATION,
        EQUIPMENT_DOWN,
        SPECIALIST_DISPATCH
    ]

    LABELS_ES = {
        DETERIORATION: "Deterioro Clinico Agudo",
        WAIT_EXCEEDED: "Tiempo Objetivo Excedido",
        RED_FLAG: "Bandera Roja Detectada",
        NO_RESOURCE: "Recurso No Disponible",
        SATURATION: "Saturacion de Capacidad",
        EQUIPMENT_DOWN: "Equipo Fuera de Servicio",
        SPECIALIST_DISPATCH: "Alerta a Medico Especialista"
    }

class AlertSeverityConstants:
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    ALL_SEVERITIES = [CRITICAL, HIGH, MEDIUM, LOW]

class Alert(db.Model):
    __tablename__ = "alert"

    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("emergency_case.id", ondelete="CASCADE"), nullable=True, index=True)
    alert_type = db.Column(db.String(40), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, default=AlertSeverityConstants.HIGH, index=True)
    message_es = db.Column(db.String(255), nullable=False)
    target_doctor_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    acknowledged_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    acknowledged_at = db.Column(db.DateTime, nullable=True)
    is_resolved = db.Column(db.Boolean, nullable=False, default=False, index=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    emergency_case = db.relationship("EmergencyCase", backref=db.backref("alerts", lazy="dynamic", cascade="all, delete-orphan"))
    target_doctor = db.relationship("User", foreign_keys=[target_doctor_id])
    acknowledger = db.relationship("User", foreign_keys=[acknowledged_by])

    @property
    def alert_type_label_es(self):
        return AlertTypeConstants.LABELS_ES.get(self.alert_type, self.alert_type)

    def to_dict(self):
        return {
            "id": self.id,
            "case_id": self.case_id,
            "case_number": self.emergency_case.case_number if self.emergency_case else None,
            "patient_name": self.emergency_case.patient.get_full_name() if (self.emergency_case and self.emergency_case.patient) else None,
            "alert_type": self.alert_type,
            "alert_type_label_es": AlertTypeConstants.LABELS_ES.get(self.alert_type, self.alert_type),
            "severity": self.severity,
            "message_es": self.message_es,
            "target_doctor_id": self.target_doctor_id,
            "target_doctor_name": self.target_doctor.full_name if self.target_doctor else None,
            "target_specialty": self.emergency_case.assigned_specialty if self.emergency_case else None,
            "destination_area_code": self.emergency_case.destination_area_code if self.emergency_case else None,
            "current_level": self.emergency_case.current_level if self.emergency_case else None,
            "is_resolved": self.is_resolved,
            "acknowledged_by": self.acknowledged_by,
            "acknowledger_name": self.acknowledger.full_name if self.acknowledger else None,
            "acknowledged_at": self.acknowledged_at.isoformat() if self.acknowledged_at else None,
            "is_synthetic": self.is_synthetic,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

