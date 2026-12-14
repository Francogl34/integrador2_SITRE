import os
import cv2
import numpy as np
from scipy.signal import butter, filtfilt
from app.services.news2_calculator import get_threshold_value

_face_cascade = None

def get_face_cascade():
    global _face_cascade
    if _face_cascade is not None:
        return _face_cascade
    try:
        cascade_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.exists(cascade_path):
            _face_cascade = cv2.CascadeClassifier(cascade_path)
    except Exception:
        pass
    return _face_cascade

def butter_bandpass_filter(data, lowcut, highcut, fs, order=3):
    nyq = 0.5 * fs
    low = max(0.01, lowcut / nyq)
    high = min(0.99, highcut / nyq)
    b, a = butter(order, [low, high], btype="band")
    return filtfilt(b, a, data)

def calculate_snr(signal, peak_freq, fs):
    n = len(signal)
    fft_vals = np.abs(np.fft.rfft(signal))
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)

    peak_band = (freqs >= (peak_freq - 0.15)) & (freqs <= (peak_freq + 0.15))
    signal_power = np.sum(fft_vals[peak_band] ** 2)

    noise_band = (freqs >= 0.7) & (freqs <= 3.5) & (~peak_band)
    noise_power = np.sum(fft_vals[noise_band] ** 2)

    if noise_power <= 1e-9:
        return 20.0

    snr_ratio = signal_power / noise_power
    snr_db = 10.0 * np.log10(max(1e-4, snr_ratio))
    return float(snr_db)

def algorithm_pos(rgb_signals, fps):
    c_norm = rgb_signals / (np.mean(rgb_signals, axis=0) + 1e-6)

    h, w, d = 0, 0, len(c_norm)
    win_len = int(fps * 1.6)
    win_len = max(8, win_len if win_len % 2 == 0 else win_len + 1)

    pulse = np.zeros(d)
    for t in range(d - win_len + 1):
        c_win = c_norm[t:t + win_len]
        c_mean = np.mean(c_win, axis=0)
        c_n = c_win / (c_mean + 1e-6)

        s1 = c_n[:, 1] - c_n[:, 2]
        s2 = c_n[:, 1] + c_n[:, 2] - 2 * c_n[:, 0]

        std_s1 = np.std(s1)
        std_s2 = np.std(s2)

        alpha = std_s1 / (std_s2 + 1e-6)
        h_win = s1 + alpha * s2
        pulse[t:t + win_len] += (h_win - np.mean(h_win))

    return pulse

def algorithm_chrom(rgb_signals, fps):
    c_norm = rgb_signals / (np.mean(rgb_signals, axis=0) + 1e-6)
    r = c_norm[:, 0]
    g = c_norm[:, 1]
    b = c_norm[:, 2]

    xs = 3.0 * r - 2.0 * g
    ys = 1.5 * r + g - 1.5 * b

    std_xs = np.std(xs)
    std_ys = np.std(ys)
    alpha = std_xs / (std_ys + 1e-6)

    chrom_pulse = xs - alpha * ys
    return chrom_pulse - np.mean(chrom_pulse)

def estimate_hr_from_signal(pulse, fps):
    filtered = butter_bandpass_filter(pulse, 0.7, 3.5, fps, order=3)
    n = len(filtered)
    fft_vals = np.abs(np.fft.rfft(filtered))
    freqs = np.fft.rfftfreq(n, d=1.0 / fps)

    valid_mask = (freqs >= 0.7) & (freqs <= 3.5)
    valid_fft = fft_vals[valid_mask]
    valid_freqs = freqs[valid_mask]

    if len(valid_fft) == 0:
        return 75.0, 0.0

    peak_idx = np.argmax(valid_fft)
    peak_freq = valid_freqs[peak_idx]

    hr_bpm = float(peak_freq * 60.0)
    snr_db = calculate_snr(filtered, peak_freq, fps)

    return round(hr_bpm, 1), round(snr_db, 2)

def estimate_rr_from_signal(pulse, fps):
    try:
        rr_filtered = butter_bandpass_filter(pulse, 0.15, 0.5, fps, order=2)
        n = len(rr_filtered)
        fft_vals = np.abs(np.fft.rfft(rr_filtered))
        freqs = np.fft.rfftfreq(n, d=1.0 / fps)

        valid_mask = (freqs >= 0.15) & (freqs <= 0.5)
        valid_fft = fft_vals[valid_mask]
        valid_freqs = freqs[valid_mask]

        if len(valid_fft) == 0:
            return 16.0

        peak_idx = np.argmax(valid_fft)
        peak_freq = valid_freqs[peak_idx]
        rr_rpm = float(peak_freq * 60.0)
        return round(rr_rpm, 1)
    except Exception:
        return 16.0

def process_video_frames(frame_list, fps=30.0, method="pos"):
    if len(frame_list) < int(fps * 5):
        raise ValueError("Longitud de video insuficiente. Se requieren al menos 5 segundos de grabacion.")

    cascade = get_face_cascade()
    temporal_rgb = []

    last_roi = None

    for frame in frame_list:
        h, w, _ = frame.shape
        if last_roi is None:
            last_roi = (int(w * 0.25), int(h * 0.20), int(w * 0.50), int(h * 0.55))

        if cascade is not None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=4, minSize=(60, 60))
            if len(faces) > 0:
                x, y, fw, fh = faces[0]
                last_roi = (x + int(fw * 0.2), y + int(fh * 0.15), int(fw * 0.6), int(fh * 0.55))

        rx, ry, rw, rh = last_roi
        rx = max(0, min(rx, w - 1))
        ry = max(0, min(ry, h - 1))
        rw = max(1, min(rw, w - rx))
        rh = max(1, min(rh, h - ry))

        roi = frame[ry:ry + rh, rx:rx + rw]
        mean_rgb = [
            float(np.mean(roi[:, :, 2])),
            float(np.mean(roi[:, :, 1])),
            float(np.mean(roi[:, :, 0]))
        ]
        temporal_rgb.append(mean_rgb)

    rgb_array = np.array(temporal_rgb, dtype=float)

    if method.lower() == "chrom":
        pulse = algorithm_chrom(rgb_array, fps)
    else:
        pulse = algorithm_pos(rgb_array, fps)

    hr, snr = estimate_hr_from_signal(pulse, fps)
    rr = estimate_rr_from_signal(pulse, fps)

    min_snr = get_threshold_value("rppg_min_snr_db", 1.5)
    is_valid = (snr >= min_snr)

    return {
        "heart_rate": hr,
        "respiratory_rate_experimental": rr,
        "signal_quality_snr_db": snr,
        "is_valid": is_valid,
        "method": method.upper(),
        "frames_processed": len(frame_list),
        "fps": fps,
        "error_message": None if is_valid else "CALIDAD DE SENAL INSUFICIENTE. REPITA LA CAPTURA FACIAL."
    }

def generate_simulated_rppg_frames(target_hr=75.0, target_rr=16.0, duration_seconds=25, fps=30, snr_db=6.0):
    n_frames = int(duration_seconds * fps)
    t = np.linspace(0, duration_seconds, n_frames, endpoint=False)

    f_hr = target_hr / 60.0
    f_rr = target_rr / 60.0

    hr_wave = np.sin(2.0 * np.pi * f_hr * t)
    rr_wave = 0.3 * np.sin(2.0 * np.pi * f_rr * t)

    noise_amp = 10.0 ** (-snr_db / 20.0)
    noise = noise_amp * np.random.randn(n_frames)

    pulse_composite = hr_wave + rr_wave + noise

    frames = []
    base_skin = np.array([140, 160, 210], dtype=np.uint8)

    for i in range(n_frames):
        frame = np.ones((160, 160, 3), dtype=np.float32) * base_skin
        delta = pulse_composite[i] * 5.0
        frame[:, :, 1] = np.clip(frame[:, :, 1] + delta, 0, 255)
        frames.append(frame.astype(np.uint8))

    return frames
