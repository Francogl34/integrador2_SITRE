import os
import sys
import random

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.extensions import db
from app.models.patient import Patient

def update_patients():
    app = create_app()
    with app.app_context():
        otb_pool = ["OTB Sarcobamba", "OTB Condebamba", "OTB Queru Queru", "OTB Temporal", "OTB Mayorazgo", "OTB Cala Cala", "OTB Cona Cona", "OTB Sarco Central"]
        reasons_pool = [
            "Infeccion Respiratoria Aguda (IRA) / Disnea",
            "Gastroenteritis Aguda / Deshidratacion",
            "Mordedura Canina / Curacion (Sospecha Rabia)",
            "Traumatismo Craneoencefalico / Herida en Cabeza",
            "Crisis Hipertensiva",
            "Dolor Abdominal Agudo / Evaluacion"
        ]

        patients = Patient.query.filter(Patient.soaps_code == None).all()
        for p in patients:
            if p.is_anonymous:
                p.sus_code = "SUS-EMERGENCIA-LEY1152"
                p.otb_origin = "Distrito 3 - Desconocida"
                p.consultation_reason = "Urgencia sin identificacion"
            else:
                p.soaps_code = f"SOAPS-2026-{random.randint(10000, 99999)}"
                p.sus_code = f"SUS-CBBA-{random.randint(100000, 999999)}"
                p.otb_origin = random.choice(otb_pool)
                p.consultation_reason = random.choice(reasons_pool)

        db.session.commit()
        print(f"{len(patients)} pacientes actualizados con datos de CSI Sarcobamba, SOAPS y SUS.")

if __name__ == "__main__":
    update_patients()
