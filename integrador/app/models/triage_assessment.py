from datetime import datetime, timezone
from app.extensions import db

class TriageAssessment(db.Model):
    __tablename__ = "triage_assessment"

    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("emergency_case.id", ondelete="CASCADE"), nullable=False, index=True)
    rules_level = db.Column(db.Integer, nullable=False)
    news2_score = db.Column(db.Integer, nullable=False)
    news2_level = db.Column(db.Integer, nullable=False)
    ml_level = db.Column(db.Integer, nullable=True)
    suggested_level = db.Column(db.Integer, nullable=False)
    final_level = db.Column(db.Integer, nullable=False)
    overridden_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    override_reason = db.Column(db.Text, nullable=True)
    ml_model_version = db.Column(db.String(50), nullable=True, default="gradient_boosting_v1")
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    emergency_case = db.relationship("EmergencyCase", backref=db.backref("triage_assessments", lazy="dynamic", cascade="all, delete-orphan"))
    evaluator = db.relationship("User", foreign_keys=[overridden_by])

    def to_dict(self):
        return {
            "id": self.id,
            "case_id": self.case_id,
            "rules_level": self.rules_level,
            "news2_score": self.news2_score,
            "news2_level": self.news2_level,
            "ml_level": self.ml_level,
            "suggested_level": self.suggested_level,
            "final_level": self.final_level,
            "is_overridden": bool(self.override_reason),
            "overridden_by": self.overridden_by,
            "override_reason": self.override_reason,
            "ml_model_version": self.ml_model_version,
            "is_synthetic": self.is_synthetic,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

