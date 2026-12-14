from datetime import datetime, timezone
from app.extensions import db

class CaseStatusConstants:
    WAITING_TRIAGE = "waiting_triage"
    TRIAGED = "triaged"
    IN_CARE = "in_care"
    OBSERVATION = "observation"
    DISCHARGED = "discharged"
    ADMITTED = "admitted"
    REFERRED = "referred"

    ALL_STATUSES = [
        WAITING_TRIAGE,
        TRIAGED,
        IN_CARE,
        OBSERVATION,
        DISCHARGED,
        ADMITTED,
        REFERRED
    ]

    STATUS_LABELS_ES = {
        WAITING_TRIAGE: "En espera de triaje",
        TRIAGED: "Clasificado en espera medica",
        IN_CARE: "En atencion medica (Sala Urgencias)",
        OBSERVATION: "En observacion transitoria",
        DISCHARGED: "Alta medica",
        ADMITTED: "Internacion corta",
        REFERRED: "Derivado a 2do/3er Nivel (Referencia SUS)"
    }


class TriageLevelConstants:
    TRIAGE_LEVEL_LABELS_ES = {
        1: "Nivel 1 · Resucitación",
        2: "Nivel 2 · Emergencia",
        3: "Nivel 3 · Urgencia",
        4: "Nivel 4 · Urgencia Menor",
        5: "Nivel 5 · No Urgente",
    }

    TRIAGE_LEVEL_SHORT_ES = {
        1: "N1 · Resucitación",
        2: "N2 · Emergencia",
        3: "N3 · Urgencia",
        4: "N4 · Menor",
        5: "N5 · No Urgente",
    }

class EmergencyCase(db.Model):
    __tablename__ = "emergency_case"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient.id", ondelete="CASCADE"), nullable=False, index=True)
    case_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    status = db.Column(db.String(30), nullable=False, default=CaseStatusConstants.WAITING_TRIAGE, index=True)
    current_level = db.Column(db.Integer, nullable=True, index=True)
    arrived_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    triaged_at = db.Column(db.DateTime, nullable=True)
    attended_at = db.Column(db.DateTime, nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)
    closure_reason = db.Column(db.String(255), nullable=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)

    referral_destination = db.Column(db.String(100), nullable=True)
    referral_reason = db.Column(db.String(255), nullable=True)
    referral_form_data = db.Column(db.Text, nullable=True)
    assigned_specialty = db.Column(db.String(100), nullable=True)
    destination_area_code = db.Column(db.String(30), nullable=True)
    destination_area_name = db.Column(db.String(150), nullable=True)

    vitals = db.relationship("VitalMeasurement", backref="emergency_case", lazy="dynamic", cascade="all, delete-orphan")
    case_red_flags = db.relationship("CaseRedFlag", backref="emergency_case", lazy="dynamic", cascade="all, delete-orphan")

    @property
    def status_label_es(self):
        return CaseStatusConstants.STATUS_LABELS_ES.get(self.status, self.status)

    @property
    def triage_label_es(self):
        return TriageLevelConstants.TRIAGE_LEVEL_LABELS_ES.get(self.current_level, "Sin Triaje")

    @property
    def triage_short_label_es(self):
        return TriageLevelConstants.TRIAGE_LEVEL_SHORT_ES.get(self.current_level, "Sin Triaje")

    @property
    def active_assignment(self):
        return self.assignments.filter_by(released_at=None).first()

    @property
    def assigned_doctor_name(self):
        act = self.active_assignment
        return act.doctor.full_name if (act and act.doctor) else None

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "patient_name": self.patient.get_full_name() if self.patient else None,
            "patient_age": self.patient.age if self.patient else None,
            "patient_gender": self.patient.gender if self.patient else None,
            "case_number": self.case_number,
            "status": self.status,
            "status_label_es": CaseStatusConstants.STATUS_LABELS_ES.get(self.status, self.status),
            "current_level": self.current_level,
            "triage_label_es": self.triage_label_es,
            "assigned_specialty": self.assigned_specialty,
            "destination_area_code": self.destination_area_code,
            "destination_area_name": self.destination_area_name,
            "assigned_doctor_name": self.assigned_doctor_name,
            "arrived_at": self.arrived_at.isoformat() if self.arrived_at else None,
            "triaged_at": self.triaged_at.isoformat() if self.triaged_at else None,
            "attended_at": self.attended_at.isoformat() if self.attended_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "closure_reason": self.closure_reason,
            "referral_destination": self.referral_destination,
            "referral_reason": self.referral_reason,
            "is_synthetic": self.is_synthetic
        }
