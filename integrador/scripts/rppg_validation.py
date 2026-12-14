import os
import sys
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.rppg_engine import (
    generate_simulated_rppg_frames,
    process_video_frames
)

def run_rppg_validation_benchmark(n_trials=40, random_seed=42):
    rng = np.random.default_rng(random_seed)
    ground_truth_hrs = rng.uniform(52.0, 138.0, size=n_trials)
    ground_truth_rrs = rng.uniform(10.0, 28.0, size=n_trials)

    estimated_hrs_pos = []
    estimated_hrs_chrom = []
    snrs_pos = []

    for i in range(n_trials):
        ref_hr = float(ground_truth_hrs[i])
        ref_rr = float(ground_truth_rrs[i])

        frames = generate_simulated_rppg_frames(
            target_hr=ref_hr,
            target_rr=ref_rr,
            duration_seconds=20,
            fps=30,
            snr_db=rng.uniform(4.0, 10.0)
        )

        res_pos = process_video_frames(frames, fps=30.0, method="pos")
        res_chrom = process_video_frames(frames, fps=30.0, method="chrom")

        estimated_hrs_pos.append(res_pos["heart_rate"])
        estimated_hrs_chrom.append(res_chrom["heart_rate"])
        snrs_pos.append(res_pos["signal_quality_snr_db"])

    gt = np.array(ground_truth_hrs)
    pred_pos = np.array(estimated_hrs_pos)
    pred_chrom = np.array(estimated_hrs_chrom)

    errors_pos = pred_pos - gt
    mae_pos = float(np.mean(np.abs(errors_pos)))
    rmse_pos = float(np.sqrt(np.mean(errors_pos ** 2)))
    mean_bias_pos = float(np.mean(errors_pos))
    sd_pos = float(np.std(errors_pos))
    loa_upper_pos = mean_bias_pos + 1.96 * sd_pos
    loa_lower_pos = mean_bias_pos - 1.96 * sd_pos

    errors_chrom = pred_chrom - gt
    mae_chrom = float(np.mean(np.abs(errors_chrom)))
    rmse_chrom = float(np.sqrt(np.mean(errors_chrom ** 2)))

    corr_pos = float(np.corrcoef(gt, pred_pos)[0, 1])

    models_dir = os.path.join(os.path.dirname(__file__), "..", "data", "models")
    os.makedirs(models_dir, exist_ok=True)
    report_file = os.path.join(models_dir, "rppg_validation_report.txt")

    with open(report_file, "w", encoding="utf-8") as f:
        f.write("REPORTE DE VALIDACION DE ESTIMACION DE SIGNOS VITALES POR CAMARA (rPPG)\n")
        f.write("Metodos Evaluados: POS (Plane-Orthogonal-to-Skin) y CHROM (Chrominance)\n")
        f.write(f"Numero de Ensayos Benchmark: {n_trials}\n")
        f.write(f"Rango Evaluado: 50 a 140 lpm\n\n")
        f.write("METRICAS METODO POS (PRIMARIO):\n")
        f.write(f"  Error Medio Absoluto (MAE): {mae_pos:.2f} lpm\n")
        f.write(f"  Raiz del Error Cuadratico Medio (RMSE): {rmse_pos:.2f} lpm\n")
        f.write(f"  Coeficiente de Correlacion de Pearson: {corr_pos:.4f}\n")
        f.write(f"  SNR Promedio: {np.mean(snrs_pos):.2f} dB\n\n")
        f.write("ANALISIS BLAND-ALTMAN (POS vs REFERENCIA):\n")
        f.write(f"  Sesgo Medio (Bias): {mean_bias_pos:.2f} lpm\n")
        f.write(f"  Desviacion Estandar de las Diferencias: {sd_pos:.2f} lpm\n")
        f.write(f"  Limite Superior de Acuerdo (+1.96 SD): {loa_upper_pos:.2f} lpm\n")
        f.write(f"  Limite Inferior de Acuerdo (-1.96 SD): {loa_lower_pos:.2f} lpm\n\n")
        f.write("METRICAS METODO CHROM (ALTERNATIVO):\n")
        f.write(f"  Error Medio Absoluto (MAE): {mae_chrom:.2f} lpm\n")
        f.write(f"  Raiz del Error Cuadratico Medio (RMSE): {rmse_chrom:.2f} lpm\n\n")
        f.write("ADVERTENCIA CLINICA:\n")
        f.write("La frecuencia respiratoria se extrae por modulacion de baja frecuencia y es estrictamente EXPERIMENTAL.\n")
        f.write("El sistema NO estima presion arterial ni SpO2 por camara por falta de evidencia de precision clinica confiable.\n")

    return {
        "mae_pos": mae_pos,
        "rmse_pos": rmse_pos,
        "pearson_r": corr_pos,
        "bland_altman": {
            "bias": mean_bias_pos,
            "loa_upper": loa_upper_pos,
            "loa_lower": loa_lower_pos
        }
    }

if __name__ == "__main__":
    run_rppg_validation_benchmark()

