from datetime import datetime, timezone
from app.extensions import db

class RedFlag(db.Model):
    __tablename__ = "red_flag"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    category = db.Column(db.String(50), nullable=False)
    description_es = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "category": self.category,
            "description_es": self.description_es,
            "is_active": self.is_active
        }

class CaseRedFlag(db.Model):
    __tablename__ = "case_red_flag"

    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("emergency_case.id", ondelete="CASCADE"), nullable=False, index=True)
    red_flag_id = db.Column(db.Integer, db.ForeignKey("red_flag.id", ondelete="CASCADE"), nullable=False, index=True)
    flagged_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    red_flag = db.relationship("RedFlag", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "case_id": self.case_id,
            "red_flag_id": self.red_flag_id,
            "code": self.red_flag.code if self.red_flag else None,
            "description_es": self.red_flag.description_es if self.red_flag else None,
            "category": self.red_flag.category if self.red_flag else None,
            "flagged_at": self.flagged_at.isoformat() if self.flagged_at else None
        }

