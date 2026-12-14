from datetime import datetime, timezone
from app.extensions import db

class EventLog(db.Model):
    __tablename__ = "event_log"

    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(80), nullable=False, index=True)
    payload = db.Column(db.JSON, nullable=True)
    emitted_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "event_type": self.event_type,
            "payload": self.payload,
            "emitted_at": self.emitted_at.isoformat() if self.emitted_at else None
        }

