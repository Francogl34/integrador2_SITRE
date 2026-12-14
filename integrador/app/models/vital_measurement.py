from datetime import datetime, timezone
from app.extensions import db

class VitalSourceConstants:
    MANUAL = "manual"
    CAMERA = "camera"
    SIMULATED = "simulated"

    ALL_SOURCES = [MANUAL, CAMERA, SIMULATED]

class ConsciousnessConstants:
    ALERT = "alert"
    VOICE = "voice"
    PAIN = "pain"
    UNRESPONSIVE = "unresponsive"
    CONFUSION = "confusion"

    ALL_STATES = [ALERT, VOICE, PAIN, UNRESPONSIVE, CONFUSION]

    LABELS_ES = {
        ALERT: "Alerta",
        VOICE: "Responde a la voz",
        PAIN: "Responde al dolor",
        UNRESPONSIVE: "No responde / Inconsciente",
        CONFUSION: "Confusion de inicio reciente"
    }

class VitalMeasurement(db.Model):
    __tablename__ = "vital_measurement"

    id = db.Column(db.Integer, primary_key=True)
    case_id = db.Column(db.Integer, db.ForeignKey("emergency_case.id", ondelete="CASCADE"), nullable=False, index=True)
    source = db.Column(db.String(20), nullable=False, default=VitalSourceConstants.MANUAL)
    heart_rate = db.Column(db.Float, nullable=True)
    respiratory_rate = db.Column(db.Float, nullable=True)
    spo2 = db.Column(db.Float, nullable=True)
    systolic_bp = db.Column(db.Float, nullable=True)
    diastolic_bp = db.Column(db.Float, nullable=True)
    temperature = db.Column(db.Float, nullable=True)
    consciousness = db.Column(db.String(30), nullable=False, default=ConsciousnessConstants.ALERT)
    on_oxygen = db.Column(db.Boolean, nullable=False, default=False)
    signal_quality = db.Column(db.Float, nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)
    measured_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

    @property
    def consciousness_label_es(self):
        return ConsciousnessConstants.LABELS_ES.get(self.consciousness, self.consciousness)

    def to_dict(self):
        return {
            "id": self.id,
            "case_id": self.case_id,
            "source": self.source,
            "heart_rate": self.heart_rate,
            "respiratory_rate": self.respiratory_rate,
            "spo2": self.spo2,
            "systolic_bp": self.systolic_bp,
            "diastolic_bp": self.diastolic_bp,
            "temperature": self.temperature,
            "consciousness": self.consciousness,
            "consciousness_label_es": ConsciousnessConstants.LABELS_ES.get(self.consciousness, self.consciousness),
            "on_oxygen": self.on_oxygen,
            "signal_quality": self.signal_quality,
            "is_synthetic": self.is_synthetic,
            "measured_at": self.measured_at.isoformat() if self.measured_at else None
        }

