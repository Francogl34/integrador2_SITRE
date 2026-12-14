from datetime import datetime, timezone
from app.extensions import db

class ConfigThreshold(db.Model):
    __tablename__ = "config_threshold"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(50), nullable=False, index=True)
    config_key = db.Column(db.String(100), unique=True, nullable=False, index=True)
    value_numeric = db.Column(db.Float, nullable=True)
    value_text = db.Column(db.String(255), nullable=True)
    unit = db.Column(db.String(30), nullable=True)
    description_es = db.Column(db.String(255), nullable=True)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self):
        return {
            "id": self.id,
            "category": self.category,
            "config_key": self.config_key,
            "value_numeric": self.value_numeric,
            "value_text": self.value_text,
            "unit": self.unit,
            "description_es": self.description_es,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

