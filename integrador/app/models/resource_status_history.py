from datetime import datetime, timezone
from app.extensions import db

class CaseResourceAssignment(db.Model):
    __tablename__ = "case_resource_assignment"

    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("emergency_case.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_area_id = db.Column(db.Integer, db.ForeignKey("resource_area.id", ondelete="SET NULL"), nullable=True, index=True)
    equipment_id = db.Column(db.Integer, db.ForeignKey("equipment.id", ondelete="SET NULL"), nullable=True, index=True)
    started_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    ended_at = db.Column(db.DateTime, nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)

    emergency_case = db.relationship("EmergencyCase", backref=db.backref("resource_assignments", lazy="dynamic", cascade="all, delete-orphan"))

    def to_dict(self):
        return {
            "id": self.id,
            "case_id": self.case_id,
            "resource_area_id": self.resource_area_id,
            "area_code": self.resource_area.code if self.resource_area else None,
            "area_name": self.resource_area.name_es if self.resource_area else None,
            "equipment_id": self.equipment_id,
            "equipment_code": self.equipment.code if self.equipment else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "is_synthetic": self.is_synthetic
        }

class ResourceStatusHistory(db.Model):
    __tablename__ = "resource_status_history"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resource_area_id = db.Column(db.Integer, db.ForeignKey("resource_area.id", ondelete="CASCADE"), nullable=True, index=True)
    equipment_id = db.Column(db.Integer, db.ForeignKey("equipment.id", ondelete="CASCADE"), nullable=True, index=True)
    old_state = db.Column(db.String(30), nullable=False)
    new_state = db.Column(db.String(30), nullable=False)
    reason = db.Column(db.String(255), nullable=True)
    changed_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.user.username if self.user else None,
            "resource_area_id": self.resource_area_id,
            "equipment_id": self.equipment_id,
            "old_state": self.old_state,
            "new_state": self.new_state,
            "reason": self.reason,
            "changed_at": self.changed_at.isoformat() if self.changed_at else None
        }

