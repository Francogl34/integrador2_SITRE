from datetime import datetime, timezone
from app.extensions import db

class Assignment(db.Model):
    __tablename__ = "assignment"

    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("emergency_case.id", ondelete="CASCADE"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    released_at = db.Column(db.DateTime, nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)

    emergency_case = db.relationship("EmergencyCase", backref=db.backref("assignments", lazy="dynamic", cascade="all, delete-orphan"))
    doctor = db.relationship("User", foreign_keys=[doctor_id])

    def to_dict(self):
        return {
            "id": self.id,
            "case_id": self.case_id,
            "case_number": self.emergency_case.case_number if self.emergency_case else None,
            "doctor_id": self.doctor_id,
            "doctor_name": self.doctor.full_name if self.doctor else None,
            "assigned_at": self.assigned_at.isoformat() if self.assigned_at else None,
            "released_at": self.released_at.isoformat() if self.released_at else None,
            "is_synthetic": self.is_synthetic
        }

