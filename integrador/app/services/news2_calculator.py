from app.models.config_threshold import ConfigThreshold

def get_threshold_value(key, default):
    try:
        t = ConfigThreshold.query.filter_by(config_key=key).first()
        if t and t.value_numeric is not None:
            return float(t.value_numeric)
    except Exception:
        pass
    return float(default)

def score_respiratory_rate(rr):
    if rr is None:
        return 0
    if rr <= 8:
        return 3
    elif 9 <= rr <= 11:
        return 1
    elif 12 <= rr <= 20:
        return 0
    elif 21 <= rr <= 24:
        return 2
    else:
        return 3

def score_spo2(spo2):
    if spo2 is None:
        return 0
    if spo2 <= 91:
        return 3
    elif 92 <= spo2 <= 93:
        return 2
    elif 94 <= spo2 <= 95:
        return 1
    else:
        return 0

def score_oxygen(on_oxygen):
    return 2 if on_oxygen else 0

def score_systolic_bp(sbp):
    if sbp is None:
        return 0
    if sbp <= 90:
        return 3
    elif 91 <= sbp <= 100:
        return 2
    elif 101 <= sbp <= 110:
        return 1
    elif 111 <= sbp <= 219:
        return 0
    else:
        return 3

def score_heart_rate(hr):
    if hr is None:
        return 0
    if hr <= 40:
        return 3
    elif 41 <= hr <= 50:
        return 1
    elif 51 <= hr <= 90:
        return 0
    elif 91 <= hr <= 110:
        return 1
    elif 111 <= hr <= 130:
        return 2
    else:
        return 3

def score_consciousness(consciousness):
    if not consciousness:
        return 0
    val = str(consciousness).lower().strip()
    if val == "alert":
        return 0
    return 3

def score_temperature(temp):
    if temp is None:
        return 0
    if temp <= 35.0:
        return 3
    elif 35.1 <= temp <= 36.0:
        return 1
    elif 36.1 <= temp <= 38.0:
        return 0
    elif 38.1 <= temp <= 39.0:
        return 1
    else:
        return 2

def calculate_news2(heart_rate=None, respiratory_rate=None, spo2=None,
                     systolic_bp=None, temperature=None, consciousness="alert",
                     on_oxygen=False):
    s_rr = score_respiratory_rate(respiratory_rate)
    s_spo2 = score_spo2(spo2)
    s_oxy = score_oxygen(on_oxygen)
    s_sbp = score_systolic_bp(systolic_bp)
    s_hr = score_heart_rate(heart_rate)
    s_cons = score_consciousness(consciousness)
    s_temp = score_temperature(temperature)

    breakdown = {
        "respiratory_rate": s_rr,
        "spo2": s_spo2,
        "oxygen": s_oxy,
        "systolic_bp": s_sbp,
        "heart_rate": s_hr,
        "consciousness": s_cons,
        "temperature": s_temp
    }
    total_score = sum(breakdown.values())
    has_score_three = any(val == 3 for val in breakdown.values())

    l1_min = get_threshold_value("news2_level_1_min_score", 7.0)
    l2_min = get_threshold_value("news2_level_2_min_score", 5.0)
    l3_min = get_threshold_value("news2_level_3_min_score", 3.0)
    l4_min = get_threshold_value("news2_level_4_min_score", 1.0)

    if total_score >= l1_min:
        news2_level = 1
    elif total_score >= l2_min or has_score_three:
        news2_level = 2
    elif total_score >= l3_min:
        news2_level = 3
    elif total_score >= l4_min:
        news2_level = 4
    else:
        news2_level = 5

    return {
        "total_score": total_score,
        "news2_level": news2_level,
        "has_extreme_parameter": has_score_three,
        "breakdown": breakdown
    }

