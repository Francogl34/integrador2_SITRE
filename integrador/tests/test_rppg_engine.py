import pytest
import numpy as np
from app.services.rppg_engine import (
    butter_bandpass_filter,
    calculate_snr,
    algorithm_pos,
    algorithm_chrom,
    estimate_hr_from_signal,
    process_video_frames,
    generate_simulated_rppg_frames
)
from app.services.admission_service import register_patient, create_case_for_patient
from app.models.vital_measurement import VitalMeasurement, VitalSourceConstants
from tests.conftest import login_client

def test_butter_bandpass_filter():
    fs = 30.0
    t = np.linspace(0, 10, int(fs * 10), endpoint=False)
    sig_1hz = np.sin(2 * np.pi * 1.0 * t)
    sig_10hz = np.sin(2 * np.pi * 10.0 * t)
    combined = sig_1hz + sig_10hz

    filtered = butter_bandpass_filter(combined, 0.7, 3.5, fs, order=3)
    fft_raw = np.abs(np.fft.rfft(combined))
    fft_filt = np.abs(np.fft.rfft(filtered))
    freqs = np.fft.rfftfreq(len(combined), d=1.0 / fs)

    idx_10hz = np.argmin(np.abs(freqs - 10.0))
    assert fft_filt[idx_10hz] < 0.1 * fft_raw[idx_10hz]

def test_rppg_pos_and_chrom_estimation():
    target_hr = 80.0
    target_rr = 18.0
    fps = 30.0

    frames = generate_simulated_rppg_frames(
        target_hr=target_hr,
        target_rr=target_rr,
        duration_seconds=15,
        fps=fps,
        snr_db=10.0
    )

    res_pos = process_video_frames(frames, fps=fps, method="pos")
    assert res_pos["is_valid"] is True
    assert abs(res_pos["heart_rate"] - target_hr) <= 4.0
    assert res_pos["signal_quality_snr_db"] > 1.5

    res_chrom = process_video_frames(frames, fps=fps, method="chrom")
    assert res_chrom["is_valid"] is True
    assert abs(res_chrom["heart_rate"] - target_hr) <= 4.0

def test_rppg_snr_rejection():
    fps = 30.0
    frames_noisy = generate_simulated_rppg_frames(
        target_hr=75.0,
        target_rr=16.0,
        duration_seconds=10,
        fps=fps,
        snr_db=-25.0
    )

    res = process_video_frames(frames_noisy, fps=fps, method="pos")
    assert res["is_valid"] is False
    assert "CALIDAD DE SENAL INSUFICIENTE" in res["error_message"]

def test_rppg_api_endpoints(client, app):
    login_client(client, "nurse1", "nurse123")

    with app.app_context():
        p = register_patient(age=38, gender="Femenino", first_name="Juana", last_name="Azurduy")
        case = create_case_for_patient(p.id)
        case_id = case.id

    res_sim = client.post(f"/rppg/process-simulation/{case_id}", json={
        "target_hr": 78,
        "target_rr": 16,
        "simulate_low_quality": False
    })
    assert res_sim.status_code == 200
    data = res_sim.get_json()["data"]
    assert data["is_valid"] is True
    assert abs(data["heart_rate"] - 78) <= 4.0

    res_apply = client.post(f"/rppg/apply/{case_id}", json={
        "heart_rate": data["heart_rate"],
        "respiratory_rate_experimental": data["respiratory_rate_experimental"],
        "signal_quality_snr_db": data["signal_quality_snr_db"],
        "manual_systolic_bp": 118,
        "manual_spo2": 98
    })
    assert res_apply.status_code == 201
    meas = res_apply.get_json()["measurement"]
    assert meas["source"] == VitalSourceConstants.CAMERA
    assert meas["heart_rate"] == data["heart_rate"]

    with app.app_context():
        vm = VitalMeasurement.query.filter_by(case_id=case_id).first()
        assert vm is not None
        assert vm.source == VitalSourceConstants.CAMERA


def test_lesion_vision_detection_and_endpoints(client, app):
    login_client(client, "nurse1", "nurse123")

    with app.app_context():
        p = register_patient(age=44, gender="Masculino", first_name="Roberto", last_name="Quiroga")
        case = create_case_for_patient(p.id)
        case_id = case.id

    expected_presets = [
        "corte_superficial",
        "corte_profundo",
        "infeccion_purulenta",
        "irritacion_cutanea",
        "inflamacion_edema",
        "quemadura_termica",
        "hematoma_contusion",
        "luxacion_dislocacion",
        "fractura_osea",
        "fractura_expuesta",
    ]
    for preset_key in expected_presets:
        res_analyze = client.post(f"/rppg/analyze-lesion/{case_id}", json={"preset": preset_key})
        assert res_analyze.status_code == 200
        payload = res_analyze.get_json()
        assert payload["status"] == "success"
        data = payload["data"]
        assert data["lesion_code"] == preset_key
        assert data["confidence_percent"] >= 55.0
        assert "erythema_inflammation_index" in data["telemetry"]
        assert "pus_exudate_index" in data["telemetry"]
        assert "irritation_foci_count" in data["telemetry"]
        assert "articular_dislocation_index" in data["telemetry"]
        assert "bleeding_status_es" in data
        assert len(data["top_predictions"]) >= 1

    res_apply = client.post(f"/rppg/apply-lesion/{case_id}", json={
        "lesion_code": "corte_profundo",
        "title_es": "Corte Profundo / Laceracion con Sangrado Activo",
        "estimated_depth_mm": 11.4,
        "confidence_percent": 94.2,
        "consultation_reason_es": "Traumatismo / Corte Profundo con Sangrado Activo - Sutura (IA Vision)",
        "flag_massive_bleeding": True
    })
    assert res_apply.status_code == 200
    assert res_apply.get_json()["status"] == "success"
