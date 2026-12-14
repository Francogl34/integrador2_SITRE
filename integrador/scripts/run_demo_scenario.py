import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.extensions import db
from app.models.resource_area import ResourceArea, AreaTypeConstants, AreaStateConstants
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import ConsciousnessConstants
from app.models.alert import Alert, AlertTypeConstants
from app.services.admission_service import register_patient, create_case_for_patient, record_vitals
from app.services.triage_engine import confirm_triage_assessment
from app.services.simulator_service import simulate_monitor_tick
from app.services.resource_service import check_critical_resource_availability

def run_demonstration_scenario():
    app = create_app()
    with app.app_context():
        print("=== INICIO DEL ESCENARIO DE DEMOSTRACION EN VIVO ===")
        print("Paso 1: Saturando todas las camas de UTI para simular capacidad cero...")
        icu_beds = ResourceArea.query.filter_by(area_type=AreaTypeConstants.ICU_BED).all()
        for bed in icu_beds:
            bed.state = AreaStateConstants.OCCUPIED
        emergency_beds = ResourceArea.query.filter_by(area_type=AreaTypeConstants.EMERGENCY_BED).all()
        for bed in emergency_beds:
            bed.state = AreaStateConstants.OCCUPIED
        db.session.commit()
        print(f"-> {len(icu_beds)} camas de UTI marcadas como OCUPADAS (100% de saturacion).")

        print("\nPaso 2: Admision de nuevo paciente en CSI Sarcobamba (Distrito 3)...")
        patient = register_patient(
            age=64,
            gender="Masculino",
            national_id="3948201 CB",
            first_name="Demetrio",
            last_name="Choque",
            soaps_code="SOAPS-2026-48192",
            sus_code="SUS-CBBA-384910",
            otb_origin="OTB Sarcobamba (Distrito 3)",
            consultation_reason="Infeccion Respiratoria Aguda Grave con Disnea y Cianosis"
        )
        case = create_case_for_patient(patient.id)
        print(f"-> Paciente ingresado: {patient.get_full_name()} ({patient.age} anos)")
        print(f"-> Ficha SOAPS: {patient.soaps_code} | Adscripcion SUS: {patient.sus_code} | OTB: {patient.otb_origin}")
        print(f"-> Caso generado: {case.case_number} (Estado: {case.status})")

        print("\nPaso 3: Evaluacion inicial de triaje...")
        v1 = record_vitals(
            case_id=case.id,
            heart_rate=88,
            respiratory_rate=18,
            spo2=95,
            systolic_bp=130,
            diastolic_bp=85,
            temperature=37.2,
            consciousness=ConsciousnessConstants.ALERT,
            on_oxygen=False
        )
        confirm_triage_assessment(case.id, final_level=3)
        print(f"-> Signos iniciales: FC={v1.heart_rate} lpm, FR={v1.respiratory_rate} rpm, SpO2={v1.spo2}%, PA=130/85")
        print(f"-> Nivel de triaje confirmado: NIVEL 3 - URGENCIA (Espera objetivo: 60 min)")

        print("\nPaso 4: Simulando evento agudo de deterioro clinico...")
        v_det = simulate_monitor_tick(case.id, deteriorate=True)
        print(f"-> Telemetria detecta caida severa de saturacion y taquicardia extrema:")
        print(f"   FC: {v_det.heart_rate} lpm | SpO2: {v_det.spo2}% | FR: {v_det.respiratory_rate} rpm | PA: {v_det.systolic_bp}/{v_det.diastolic_bp} | Conciencia: {v_det.consciousness}")

        db.session.refresh(case)
        print(f"\nPaso 5: Elevacion reactiva del nivel de triaje en tiempo real:")
        print(f"-> Nuevo nivel asignado automaticamente: NIVEL {case.current_level} - RESUCITACION (CRITICO)")

        alert_det = Alert.query.filter_by(case_id=case.id, alert_type=AlertTypeConstants.DETERIORATION).order_by(Alert.id.desc()).first()
        if alert_det:
            print(f"-> Alerta emitida al equipo medico: [{alert_det.severity.upper()}] {alert_det.message_es}")

        print("\nPaso 6: Evaluacion de recursos criticos para Nivel 1...")
        check = check_critical_resource_availability(level=case.current_level, case_id=case.id)
        print(f"-> Camas compatibles libres (Emergencia/UTI): {check['free_beds_count']}")
        print(f"-> Sugerencia del sistema:")
        print(f"   *** {check['message_es']} ***")

        alert_res = Alert.query.filter_by(case_id=case.id, alert_type=AlertTypeConstants.NO_RESOURCE).order_by(Alert.id.desc()).first()
        if alert_res:
            print(f"-> Alerta de falta de recursos despachada: [{alert_res.severity.upper()}] {alert_res.message_es}")

        print("\nPaso 7: Activacion de Referencia SUS (Ley 1152) y Despacho de Ambulancia...")
        case.status = CaseStatusConstants.REFERRED
        case.referral_destination = "Complejo Hospitalario Viedma (Tercer Nivel - UTI)"
        case.referral_reason = "Carencia de UTI en Primer Nivel - Deterioro hemodinamico agudo"
        case.closure_reason = f"Derivado a {case.referral_destination}: {case.referral_reason}"
        db.session.commit()
        print(f"-> Formulario Oficial de Referencia emitido hacia: {case.referral_destination}")
        print(f"-> Justificacion normativa: Establecimiento de Primer Nivel (CSI Sarcobamba) no cuenta con UTI ni quirofano complejo.")
        print(f"-> Movil de Ambulancia AMB-01 asignado para traslado asistido con soporte vital.")

        print("\n=== ESCENARIO DE DEMOSTRACION COMPLETADO EXITOSAMENTE ===")

if __name__ == "__main__":
    run_demonstration_scenario()

