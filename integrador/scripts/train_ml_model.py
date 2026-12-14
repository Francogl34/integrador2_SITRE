import os
import sys
import csv
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix
import joblib

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

def generate_synthetic_triage_dataset(n_samples=10000, random_seed=42):
    rng = np.random.default_rng(random_seed)

    ages = rng.integers(18, 90, size=n_samples)
    levels = rng.choice([1, 2, 3, 4, 5], size=n_samples, p=[0.10, 0.20, 0.35, 0.25, 0.10])

    features = []

    for i in range(n_samples):
        lvl = levels[i]
        age = int(ages[i])

        if lvl == 1:
            hr = int(rng.choice([rng.integers(25, 41), rng.integers(135, 180)]))
            rr = int(rng.choice([rng.integers(4, 9), rng.integers(28, 45)]))
            spo2 = int(rng.integers(70, 89))
            sbp = int(rng.choice([rng.integers(60, 85), rng.integers(220, 250)]))
            dbp = int(sbp * rng.uniform(0.5, 0.7))
            temp = round(float(rng.choice([rng.uniform(33.0, 35.0), rng.uniform(39.2, 41.5)])), 1)
            cons = int(rng.choice([0, 1], p=[0.1, 0.9]))
            oxy = int(rng.choice([0, 1], p=[0.2, 0.8]))
            rf = int(rng.choice([0, 1], p=[0.4, 0.6]))
        elif lvl == 2:
            hr = int(rng.choice([rng.integers(41, 51), rng.integers(111, 134)]))
            rr = int(rng.choice([rng.integers(9, 12), rng.integers(21, 27)]))
            spo2 = int(rng.integers(89, 94))
            sbp = int(rng.choice([rng.integers(86, 100), rng.integers(180, 219)]))
            dbp = int(sbp * rng.uniform(0.55, 0.75))
            temp = round(float(rng.choice([rng.uniform(35.1, 36.0), rng.uniform(38.3, 39.1)])), 1)
            cons = int(rng.choice([0, 1], p=[0.6, 0.4]))
            oxy = int(rng.choice([0, 1], p=[0.5, 0.5]))
            rf = 0
        elif lvl == 3:
            hr = int(rng.integers(91, 110))
            rr = int(rng.integers(18, 22))
            spo2 = int(rng.integers(94, 96))
            sbp = int(rng.integers(101, 140))
            dbp = int(sbp * rng.uniform(0.6, 0.8))
            temp = round(float(rng.uniform(37.5, 38.3)), 1)
            cons = 0
            oxy = int(rng.choice([0, 1], p=[0.8, 0.2]))
            rf = 0
        elif lvl == 4:
            hr = int(rng.integers(60, 90))
            rr = int(rng.integers(14, 19))
            spo2 = int(rng.integers(96, 99))
            sbp = int(rng.integers(110, 135))
            dbp = int(sbp * rng.uniform(0.65, 0.8))
            temp = round(float(rng.uniform(36.5, 37.6)), 1)
            cons = 0
            oxy = 0
            rf = 0
        else:
            hr = int(rng.integers(65, 80))
            rr = int(rng.integers(14, 18))
            spo2 = int(rng.integers(97, 100))
            sbp = int(rng.integers(115, 128))
            dbp = int(sbp * rng.uniform(0.65, 0.75))
            temp = round(float(rng.uniform(36.3, 37.1)), 1)
            cons = 0
            oxy = 0
            rf = 0

        features.append([
            age, hr, rr, spo2, sbp, dbp, temp, cons, oxy, rf
        ])

    return np.array(features, dtype=float), np.array(levels, dtype=int)

def train_and_evaluate_model():
    X, y = generate_synthetic_triage_dataset(n_samples=10000, random_seed=42)

    data_dir = os.path.join(os.path.dirname(__file__), "..", "data", "synthetic")
    models_dir = os.path.join(os.path.dirname(__file__), "..", "data", "models")
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(models_dir, exist_ok=True)

    csv_path = os.path.join(data_dir, "training_patients.csv")
    feature_cols = [
        "age", "heart_rate", "respiratory_rate", "spo2",
        "systolic_bp", "diastolic_bp", "temperature",
        "consciousness_code", "on_oxygen", "has_red_flags"
    ]

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(feature_cols + ["urgency_level"])
        for i in range(len(y)):
            writer.writerow(list(X[i]) + [y[i]])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    clf = GradientBoostingClassifier(
        n_estimators=100,
        learning_rate=0.1,
        max_depth=4,
        random_state=42
    )
    clf.fit(X_train, y_train)

    y_pred = clf.predict(X_test)

    undertriage_count = int(np.sum(y_pred > y_test))
    undertriage_rate = float(undertriage_count / len(y_test))

    model_path = os.path.join(models_dir, "gradient_boosting_triage_v1.pkl")
    joblib.dump({
        "model": clf,
        "feature_cols": feature_cols,
        "version": "gradient_boosting_v1"
    }, model_path)

    report_path = os.path.join(models_dir, "model_metrics_report.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("REPORTE DE METRICAS DEL MODELO DE APRENDIZAJE AUTOMATICO DE TRIAJE\n")
        f.write("Modelo: GradientBoostingClassifier (scikit-learn)\n")
        f.write("Dataset: 10,000 pacientes sinteticos de emergencia\n\n")
        f.write("MATRIZ DE CONFUSION:\n")
        f.write(str(confusion_matrix(y_test, y_pred)))
        f.write("\n\nREPORTE DE CLASIFICACION:\n")
        f.write(classification_report(y_test, y_pred))
        f.write(f"\nTASA DE SUB-TRIAJE EN DATOS CRUDOS DE PRUEBA: {undertriage_rate * 100:.2f}%\n")
        f.write("NOTA DE SEGURIDAD ARQUITECTONICA: El motor de triaje implementa la regla dura\n")
        f.write("de seguridad donde el nivel ML nunca puede rebajar la urgencia asignada por reglas o NEWS2.\n")

    return clf, undertriage_rate

if __name__ == "__main__":
    train_and_evaluate_model()
