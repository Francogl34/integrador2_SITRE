import os
import joblib
import numpy as np

_model_cache = None

def get_model():
    global _model_cache
    if _model_cache is not None:
        return _model_cache

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    model_path = os.path.join(base_dir, "data", "models", "gradient_boosting_triage_v1.pkl")

    if os.path.exists(model_path):
        try:
            _model_cache = joblib.load(model_path)
            return _model_cache
        except Exception:
            pass

    return None

def predict_ml_triage_level(age=35, heart_rate=80, respiratory_rate=16, spo2=98,
                            systolic_bp=120, diastolic_bp=80, temperature=36.8,
                            consciousness="alert", on_oxygen=False, has_red_flags=False):
    model_bundle = get_model()
    if not model_bundle or "model" not in model_bundle:
        return 5, "fallback_heuristic"

    model = model_bundle["model"]
    cons_code = 0 if str(consciousness).lower().strip() == "alert" else 1
    oxy_code = 1 if on_oxygen else 0
    rf_code = 1 if has_red_flags else 0

    vector = np.array([[
        float(age or 35),
        float(heart_rate or 80),
        float(respiratory_rate or 16),
        float(spo2 or 98),
        float(systolic_bp or 120),
        float(diastolic_bp or 80),
        float(temperature or 36.8),
        float(cons_code),
        float(oxy_code),
        float(rf_code)
    ]])

    pred = model.predict(vector)[0]
    return int(pred), model_bundle.get("version", "gradient_boosting_v1")

