import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.extensions import db
from app.models.resource_area import ResourceArea, AreaTypeConstants
from app.models.equipment import Equipment, EquipmentTypeConstants

def update_names():
    app = create_app()
    with app.app_context():
        area_names = {
            "C-EMG-01": "Cubiculo 1 - Reanimacion y Paro (CSI Sarcobamba)",
            "C-EMG-02": "Cubiculo 2 - Procedimientos y Suturas (CSI Sarcobamba)",
            "C-EMG-03": "Cubiculo 3 - Hidratacion y Oxigeno (CSI Sarcobamba)",
            "C-EMG-04": "Cama Urgencias Red 2do Nivel (Hosp. del Norte)",
            "C-EMG-05": "Cama Urgencias Red 2do Nivel (Hosp. del Norte)",
            "C-EMG-06": "Cama Urgencias Red 2do Nivel (Hosp. del Sur)",
            "C-EMG-07": "Cama Urgencias Red 2do Nivel (Hosp. del Sur)",
            "C-EMG-08": "Cama Urgencias Red 3er Nivel (Hosp. Viedma)",
            "C-EMG-09": "Cama Urgencias Red 3er Nivel (Hosp. Viedma)",
            "C-EMG-10": "Cama Urgencias Red 3er Nivel (Hosp. Viedma)",
            "C-OBS-01": "Cama Observacion Corta Adultos 01 (CSI Sarcobamba)",
            "C-OBS-02": "Cama Observacion Corta Adultos 02 (CSI Sarcobamba)",
            "C-OBS-03": "Cama Observacion Corta Adultos 03 (CSI Sarcobamba)",
            "C-OBS-04": "Cama Observacion Corta Adultos 04 (CSI Sarcobamba)",
            "C-OBS-05": "Cama Observacion Materno-Obstetrica 01 (CSI Sarcobamba)",
            "C-OBS-06": "Cama Observacion Materno-Obstetrica 02 (CSI Sarcobamba)",
            "SP-01": "Sala de Curaciones y Suturas (CSI Sarcobamba)",
            "SP-02": "Sala de Inmovilizacion y Lavados (CSI Sarcobamba)",
            "QX-01": "Quirofano Red 2do Nivel Hosp. del Norte 01",
            "QX-02": "Quirofano Red 2do Nivel Hosp. del Norte 02",
            "QX-03": "Quirofano Red 3er Nivel Hosp. Viedma 01",
            "QX-04": "Quirofano Red 3er Nivel Hosp. Viedma 02",
        }
        for code, name in area_names.items():
            ra = ResourceArea.query.filter_by(code=code).first()
            if ra:
                ra.name_es = name

        for i in range(1, 9):
            code = f"C-UTI-{i:02d}"
            ra = ResourceArea.query.filter_by(code=code).first()
            if ra:
                ra.name_es = f"Cama UTI Red Referencia 3er Nivel Hosp. Viedma {i:02d}"

        eq_locations = {
            "MON-01": "Cubiculo 1 - Reanimacion (CSI Sarcobamba)",
            "MON-02": "Cubiculo 2 - Procedimientos (CSI Sarcobamba)",
            "MON-03": "Cubiculo 3 - Hidratacion (CSI Sarcobamba)",
            "DESF-01": "Carro de Paro Urgencias 24h (CSI Sarcobamba)",
            "RX-01": "Servicio de Radiologia (Mar/Jue 08:00-20:00)",
            "ECO-01": "Servicio de Ecografia (Mar/Jue 08:00-20:00)",
            "VM-01": "Movil AMB-01 de Traslado / Soporte Vital",
        }
        for code, loc in eq_locations.items():
            eq = Equipment.query.filter_by(code=code).first()
            if eq:
                eq.location_es = loc

        db.session.commit()
        print("Nombres de recursos actualizados a la infraestructura real de CSI Sarcobamba.")

if __name__ == "__main__":
    update_names()
