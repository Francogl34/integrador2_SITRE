from app.extensions import db

class EquipmentTypeConstants:
    VENTILATOR = "ventilator"
    MONITOR = "monitor"
    DEFIBRILLATOR = "defibrillator"
    INFUSION_PUMP = "infusion_pump"
    XRAY = "xray"
    ULTRASOUND = "ultrasound"
    CT_SCANNER = "ct_scanner"

    ALL_TYPES = [
        VENTILATOR,
        MONITOR,
        DEFIBRILLATOR,
        INFUSION_PUMP,
        XRAY,
        ULTRASOUND,
        CT_SCANNER
    ]

    LABELS_ES = {
        VENTILATOR: "Ventilador Mecanico",
        MONITOR: "Monitor Multiparametrico",
        DEFIBRILLATOR: "Desfibrilador Bifasico",
        INFUSION_PUMP: "Bomba de Infusion",
        XRAY: "Equipo de Rayos X Movil",
        ULTRASOUND: "Ecografo Portatil",
        CT_SCANNER: "Tomografo Computarizado"
    }

class EquipmentStateConstants:
    AVAILABLE = "available"
    IN_USE = "in_use"
    OUT_OF_SERVICE = "out_of_service"
    MAINTENANCE = "maintenance"

    ALL_STATES = [AVAILABLE, IN_USE, OUT_OF_SERVICE, MAINTENANCE]

    LABELS_ES = {
        AVAILABLE: "Disponible",
        IN_USE: "En Uso",
        OUT_OF_SERVICE: "Fuera de Servicio",
        MAINTENANCE: "En Mantenimiento"
    }

class Equipment(db.Model):
    __tablename__ = "equipment"

    id = db.Column(db.Integer, primary_key=True)
    equipment_type = db.Column(db.String(40), nullable=False, index=True)
    code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    location_es = db.Column(db.String(100), nullable=False)
    state = db.Column(db.String(25), nullable=False, default=EquipmentStateConstants.AVAILABLE, index=True)
    is_synthetic = db.Column(db.Boolean, nullable=False, default=True)

    history = db.relationship("ResourceStatusHistory", backref="equipment", lazy="dynamic", cascade="all, delete-orphan")
    assignments = db.relationship("CaseResourceAssignment", backref="equipment", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "equipment_type": self.equipment_type,
            "equipment_type_label_es": EquipmentTypeConstants.LABELS_ES.get(self.equipment_type, self.equipment_type),
            "code": self.code,
            "location_es": self.location_es,
            "state": self.state,
            "state_label_es": EquipmentStateConstants.LABELS_ES.get(self.state, self.state),
            "is_synthetic": self.is_synthetic
        }

