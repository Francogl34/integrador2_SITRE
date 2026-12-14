import random
from app.extensions import db
from app.models.emergency_case import EmergencyCase
from app.models.vital_measurement import VitalMeasurement, VitalSourceConstants, ConsciousnessConstants
from app.services.admission_service import record_vitals

def simulate_monitor_tick(case_id, deteriorate=False):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        raise ValueError("Caso no encontrado.")

    last_vital = case.vitals.order_by(VitalMeasurement.measured_at.desc()).first()

    if deteriorate:
        hr = 138.0
        rr = 28.0
        spo2 = 87.0
        sbp = 82.0
        dbp = 50.0
        temp = 39.2
        cons = ConsciousnessConstants.CONFUSION
        on_oxy = True
    else:
        base_hr = last_vital.heart_rate if (last_vital and last_vital.heart_rate) else 75.0
        base_rr = last_vital.respiratory_rate if (last_vital and last_vital.respiratory_rate) else 16.0
        base_spo2 = last_vital.spo2 if (last_vital and last_vital.spo2) else 97.0
        base_sbp = last_vital.systolic_bp if (last_vital and last_vital.systolic_bp) else 120.0
        base_temp = last_vital.temperature if (last_vital and last_vital.temperature) else 36.6

        hr = round(float(base_hr + random.uniform(-3.0, 3.0)), 1)
        rr = round(float(base_rr + random.uniform(-1.0, 1.0)), 1)
        spo2 = round(float(min(100.0, max(92.0, base_spo2 + random.uniform(-1.0, 1.0)))), 1)
        sbp = round(float(base_sbp + random.uniform(-4.0, 4.0)), 1)
        dbp = round(float(sbp * 0.65), 1)
        temp = round(float(base_temp + random.uniform(-0.1, 0.1)), 1)
        cons = last_vital.consciousness if last_vital else ConsciousnessConstants.ALERT
        on_oxy = last_vital.on_oxygen if last_vital else False

    meas = record_vitals(
        case_id=case.id,
        source=VitalSourceConstants.SIMULATED,
        heart_rate=hr,
        respiratory_rate=rr,
        spo2=spo2,
        systolic_bp=sbp,
        diastolic_bp=dbp,
        temperature=temp,
        consciousness=cons,
        on_oxygen=on_oxy,
        signal_quality=1.0
    )
    return meas

