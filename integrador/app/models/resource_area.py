from datetime import datetime, timezone
from app.extensions import db

class AreaTypeConstants:
    EMERGENCY_BED = "emergency_bed"
    OBSERVATION_BED = "observation_bed"
    ICU_BED = "icu_bed"
    OPERATING_ROOM = "operating_room"
    PROCEDURE_ROOM = "procedure_room"

    ALL_TYPES = [
        EMERGENCY_BED,
        OBSERVATION_BED,
        ICU_BED,
        OPERATING_ROOM,
        PROCEDURE_ROOM
    ]

    LABELS_ES = {
        EMERGENCY_BED: "Camas de Emergencia",
        OBSERVATION_BED: "Camas de Observacion",
        ICU_BED: "Unidad de Terapia Intensiva (UTI)",
        OPERATING_ROOM: "Quirofanos de Emergencia",
        PROCEDURE_ROOM: "Salas de Procedimientos"
    }

class AreaStateConstants:
    FREE = "free"
    OCCUPIED = "occupied"
    CLEANING = "cleaning"
    MAINTENANCE = "maintenance"
    RESERVED = "reserved"

    ALL_STATES = [FREE, OCCUPIED, CLEANING, MAINTENANCE, RESERVED]

    LABELS_ES = {
        FREE: "Libre",
        OCCUPIED: "Ocupada",
        CLEANING: "En Limpieza",
        MAINTENANCE: "En Mantenimiento",
        RESERVED: "Reservada"
    }

class ResourceArea(db.Model):
    __tablename__ = "resource_area"

    id = db.Column(db.Integer, primary_key=True)
    area_type = db.Column(db.String(40), nullable=False, index=True)
    code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    name_es = db.Column(db.String(100), nullable=False)
    state = db.Column(db.String(25), nullable=False, default=AreaStateConstants.FREE, index=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)

    history = db.relationship("ResourceStatusHistory", backref="resource_area", lazy="dynamic", cascade="all, delete-orphan")
    assignments = db.relationship("CaseResourceAssignment", backref="resource_area", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "area_type": self.area_type,
            "area_type_label_es": AreaTypeConstants.LABELS_ES.get(self.area_type, self.area_type),
            "code": self.code,
            "name_es": self.name_es,
            "state": self.state,
            "state_label_es": AreaStateConstants.LABELS_ES.get(self.state, self.state),
            "is_synthetic": self.is_synthetic
        }

