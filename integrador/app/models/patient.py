from datetime import datetime, timezone
from app.extensions import db

class Patient(db.Model):
    __tablename__ = "patient"

    id = db.Column(db.Integer, primary_key=True)
    national_id = db.Column(db.String(30), nullable=True, index=True)
    first_name = db.Column(db.String(80), nullable=True)
    last_name = db.Column(db.String(80), nullable=True)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(20), nullable=False)
    is_anonymous = db.Column(db.Boolean, nullable=False, default=False)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    soaps_code = db.Column(db.String(40), nullable=True, index=True)
    sus_code = db.Column(db.String(40), nullable=True, index=True)
    otb_origin = db.Column(db.String(100), nullable=True)
    consultation_reason = db.Column(db.String(200), nullable=True)

    cases = db.relationship("EmergencyCase", backref="patient", lazy="dynamic", cascade="all, delete-orphan")

    def get_full_name(self):
        if self.is_anonymous or not self.first_name:
            return f"Paciente NN #{self.id}"
        return f"{self.first_name} {self.last_name or ''}".strip()

    def to_dict(self):
        return {
            "id": self.id,
            "national_id": self.national_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "full_name": self.get_full_name(),
            "age": self.age,
            "gender": self.gender,
            "is_anonymous": self.is_anonymous,
            "is_synthetic": self.is_synthetic,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "soaps_code": self.soaps_code,
            "sus_code": self.sus_code,
            "otb_origin": self.otb_origin,
            "consultation_reason": self.consultation_reason
        }
