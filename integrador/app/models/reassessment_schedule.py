from datetime import datetime, timezone
from app.extensions import db

class ReassessmentStatusConstants:
    PENDING = "pending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class ReassessmentSchedule(db.Model):
    __tablename__ = "reassessment_schedule"

    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("emergency_case.id", ondelete="CASCADE"), nullable=False, index=True)
    scheduled_for = db.Column(db.DateTime, nullable=False, index=True)
    target_interval_minutes = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default=ReassessmentStatusConstants.PENDING, index=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)

    emergency_case = db.relationship("EmergencyCase", backref=db.backref("reassessment_schedules", lazy="dynamic", cascade="all, delete-orphan"))

    def to_dict(self):
        return {
            "id": self.id,
            "case_id": self.case_id,
            "case_number": self.emergency_case.case_number if self.emergency_case else None,
            "scheduled_for": self.scheduled_for.isoformat() if self.scheduled_for else None,
            "target_interval_minutes": self.target_interval_minutes,
            "status": self.status,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "is_synthetic": self.is_synthetic
        }

