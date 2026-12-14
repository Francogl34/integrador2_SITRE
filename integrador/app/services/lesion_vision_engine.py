import base64
import os
import cv2
import joblib
import numpy as np

LESION_CLASSES = {
    "corte_superficial": {
        "code": "corte_superficial",
        "title_es": "Corte o Herida Superficial",
        "depth_category_es": "Superficial (Epidermis / Dermis papilar, < 3 mm)",
        "severity_es": "Leve a Moderada",
        "suggested_triage_level": 4,
        "suggested_level_label_es": "Nivel 4 - Urgencia Menor (120 min)",
        "consultation_reason_es": "Herida / Corte Superficial - Curacion Local (IA Vision)",
        "sarcobamba_protocol_es": (
            "Lavado profuso con solucion fisiologica, antisepsia con povidona yodada/clorhexidina "
            "y curacion plana o afrontamiento cutaneo simple en Sala de Curaciones (SP-01). "
            "Resolucion completa en Primer Nivel (CSI Sarcobamba) sin necesidad de referencia."
        ),
        "recommended_area_code": "SP-01",
        "triggers_red_flag": False,
        "red_flag_code": None,
        "hud_color": "#2d6a4f"
    },
    "corte_profundo": {
        "code": "corte_profundo",
        "title_es": "Corte Profundo / Herida con Sangrado Activo",
        "depth_category_es": "Profundo (Tejido celular subcutaneo / plano muscular o vascular, > 5 mm)",
        "severity_es": "Alta - Riesgo Hemorragico",
        "suggested_triage_level": 2,
        "suggested_level_label_es": "Nivel 2 - Emergencia (10 min)",
        "consultation_reason_es": "Traumatismo / Corte Profundo con Sangrado Activo - Sutura (IA Vision)",
        "sarcobamba_protocol_es": (
            "Hemostasia compresiva directa inmediata, canalizacion venosa si hay compromiso hemodinamico "
            "y sutura por planos bajo anestesia local en Cubiculo 2 de Procedimientos (C-EMG-02). "
            "Si presenta compromiso arterial, nervioso o tendinoso profundo, estabilizar y emitir "
            "Formulario Oficial de Referencia SUS hacia Hospital del Norte (2do Nivel) o Viedma (3er Nivel)."
        ),
        "recommended_area_code": "C-EMG-02",
        "triggers_red_flag": False,
        "red_flag_code": "MASSIVE_HEMORRHAGE",
        "hud_color": "#991b1b"
    },
    "infeccion_purulenta": {
        "code": "infeccion_purulenta",
        "title_es": "Infeccion Cutanea / Herida con Pus (Exudado Purulento)",
        "depth_category_es": "Tejido Infectado (Exudado purulento amarillento/crema + halo inflamatorio)",
        "severity_es": "Moderada a Alta - Riesgo de Celulitis / Absceso",
        "suggested_triage_level": 3,
        "suggested_level_label_es": "Nivel 3 - Urgencia (60 min) / Nivel 2 si fiebre o sepsis",
        "consultation_reason_es": "Herida Infectada con Pus / Celulitis Localizada - Curacion y Antibiotico (IA Vision)",
        "sarcobamba_protocol_es": (
            "Aseo quirurgico y curacion antiseptica esteril en Sala de Curaciones (SP-01); "
            "evaluar drenaje si existe absceso fluctuante, iniciar esquema antibiotico segun guia clinica "
            "y controlar temperatura y signos vitales. Si presenta fiebre >38.5 C, taquicardia o diseminacion rapida, "
            "escalar a Nivel 2 y referir por SUS."
        ),
        "recommended_area_code": "SP-01",
        "triggers_red_flag": False,
        "red_flag_code": None,
        "hud_color": "#9c7322"
    },
    "irritacion_cutanea": {
        "code": "irritacion_cutanea",
        "title_es": "Irritacion Cutanea / Dermatitis o Rash Eritematoso",
        "depth_category_es": "Superficial Epidermica (Eritema macular/papular disperso sin pus ni ruptura)",
        "severity_es": "Leve - Reaccion Cutanea / Alergia Local",
        "suggested_triage_level": 4,
        "suggested_level_label_es": "Nivel 4 - Urgencia Menor (120 min) / Nivel 5 si cronico",
        "consultation_reason_es": "Irritacion Cutanea / Dermatitis Aguda - Valoracion Clinica (IA Vision)",
        "sarcobamba_protocol_es": (
            "Lavado suave con solucion fisiologica o agua limpia, retirar agente irritante, "
            "valorar prurito o lesiones en Sala SP-01 y considerar antihistaminico o topico segun criterio medico. "
            "Descartar signos de anafilaxia (disnea, edema labial/lingual o urticaria generalizada)."
        ),
        "recommended_area_code": "SP-01",
        "triggers_red_flag": False,
        "red_flag_code": None,
        "hud_color": "#a44a3f"
    },
    "inflamacion_edema": {
        "code": "inflamacion_edema",
        "title_es": "Inflamacion / Edema Localizado y Eritema",
        "depth_category_es": "Inflamacion Tisular / Periarticular (Rubor, aumento de volumen y tension dermica)",
        "severity_es": "Moderada - Evaluacion de Flogosis",
        "suggested_triage_level": 3,
        "suggested_level_label_es": "Nivel 3 - Urgencia (60 min) / Nivel 4 segun dolor",
        "consultation_reason_es": "Inflamacion / Edema Localizado con Eritema - Valoracion Clinica (IA Vision)",
        "sarcobamba_protocol_es": (
            "Evaluar signos de flogosis (rubor, calor, tumor, dolor) y descartar celulitis infecciosa o "
            "artritis septica en Sala de Curaciones (SP-01). Delimitar borde del eritema con marcador dermico, "
            "aplicar frio local, elevacion y analgesia antiinflamatoria segun indicacion medica."
        ),
        "recommended_area_code": "SP-01",
        "triggers_red_flag": False,
        "red_flag_code": None,
        "hud_color": "#b5542c"
    },
    "quemadura_termica": {
        "code": "quemadura_termica",
        "title_es": "Quemadura Termica / Flictena (1er - 2do Grado)",
        "depth_category_es": "Lesion Dermica Termica (Eritema intenso y flictenas superficiales)",
        "severity_es": "Moderada a Alta - Lesion Termica",
        "suggested_triage_level": 3,
        "suggested_level_label_es": "Nivel 3 - Urgencia (60 min) / Nivel 2 si >10% SCQ",
        "consultation_reason_es": "Quemadura Termica Superficial / Espesor Parcial - Curacion Esteril (IA Vision)",
        "sarcobamba_protocol_es": (
            "Irrigacion suave con solucion fisiologica fresca (evitar hielo directo), cobertura esteril no adherente "
            "con sulfadiazina de plata o gasa vaselinada en Sala SP-01 sin puncionar flictenas integras, analgesia y "
            "profilaxis antitetanica. Si afecta cara, manos, genitales, via aerea o >10% SCQ, referir urgente por SUS."
        ),
        "recommended_area_code": "SP-01",
        "triggers_red_flag": False,
        "red_flag_code": None,
        "hud_color": "#9c4138"
    },
    "hematoma_contusion": {
        "code": "hematoma_contusion",
        "title_es": "Hematoma / Contusion Profunda (Equimosis)",
        "depth_category_es": "Subcutaneo Cerrado (Extravasacion hematica sin ruptura cutanea abierta)",
        "severity_es": "Leve a Moderada - Trauma Contuso",
        "suggested_triage_level": 4,
        "suggested_level_label_es": "Nivel 4 - Urgencia Menor (120 min) / Nivel 3 si expansivo",
        "consultation_reason_es": "Hematoma / Contusion Cerrada con Equimosis - Control Local (IA Vision)",
        "sarcobamba_protocol_es": (
            "Compresa fria local intermitente (15-20 min), elevacion de la extremidad y analgesia en Sala SP-01. "
            "Medir perimetro para vigilar expansion activa o signos de sindrome compartimental. "
            "Si el trauma contuso compromete craneo, torax o abdomen con dolor intenso, escalar a Nivel 2."
        ),
        "recommended_area_code": "SP-01",
        "triggers_red_flag": False,
        "red_flag_code": None,
        "hud_color": "#4a4e69"
    },
    "luxacion_dislocacion": {
        "code": "luxacion_dislocacion",
        "title_es": "Luxacion / Dislocacion Articular",
        "depth_category_es": "Compromiso Articular (Perdida de congruencia articular y deformidad en escalon)",
        "severity_es": "Alta - Urgencia Traumatologica",
        "suggested_triage_level": 2,
        "suggested_level_label_es": "Nivel 2 - Emergencia (10 min)",
        "consultation_reason_es": "Sospecha de Luxacion / Dislocacion Articular - Inmovilizacion y Referencia (IA Vision)",
        "sarcobamba_protocol_es": (
            "Inmovilizacion inmediata en la posicion anatomica encontrada en Sala de Inmovilizacion (SP-02); "
            "NO intentar reduccion forzada sin estudio radiografico previo. Verificar pulsos distales, "
            "llenado capilar y sensibilidad neurovascular, administrar analgesia parenteral y emitir Referencia SUS "
            "en Ambulancia AMB-01 a Hospital del Norte (2do Nivel) o Viedma (3er Nivel) para reduccion traumatologica."
        ),
        "recommended_area_code": "SP-02",
        "triggers_red_flag": False,
        "red_flag_code": None,
        "hud_color": "#b45309"
    },
    "fractura_osea": {
        "code": "fractura_osea",
        "title_es": "Posible Fractura / Deformidad Osea Traumatica",
        "depth_category_es": "Compromiso Estructural Oseo / Periarticular (Discontinuidad cortical o angulacion)",
        "severity_es": "Alta - Trauma Osteoarticular",
        "suggested_triage_level": 2,
        "suggested_level_label_es": "Nivel 2 - Emergencia (10 min) / Nivel 3 - Urgencia",
        "consultation_reason_es": "Sospecha de Fractura Osea / Trauma Osteoarticular - Inmovilizacion y Referencia (IA Vision)",
        "sarcobamba_protocol_es": (
            "Inmovilizacion primaria con ferula rigida en Sala de Inmovilizacion (SP-02), evaluacion "
            "neurovascular distal y analgesia parenteral. Verificar disponibilidad de Rayos X local "
            "(Martes y Jueves 08:00-20:00); si ocurre fuera de horario o requiere reduccion quirurgica / "
            "traumatologia, generar Referencia SUS y traslado en Ambulancia AMB-01 a 2do o 3er Nivel."
        ),
        "recommended_area_code": "SP-02",
        "triggers_red_flag": False,
        "red_flag_code": None,
        "hud_color": "#2c5270"
    },
    "fractura_expuesta": {
        "code": "fractura_expuesta",
        "title_es": "Fractura Expuesta / Trauma Grave con Herida Abierta",
        "depth_category_es": "Profundo Critico (Exposicion osea + laceracion de tejidos blandos y hemorragia)",
        "severity_es": "Critica - Riesgo Vital / Funcional Inmediato",
        "suggested_triage_level": 1,
        "suggested_level_label_es": "Nivel 1 - Resucitacion / Atencion Inmediata (0 min)",
        "consultation_reason_es": "Fractura Expuesta / Trauma Grave con Hemorragia - Referencia Inmediata SUS (IA Vision)",
        "sarcobamba_protocol_es": (
            "Atencion inmediata en Cubiculo 1 de Reanimacion (C-EMG-01): control de hemorragia, cobertura "
            "esteril humeda, inmovilizacion alineada, doble via venosa, antibioticoterapia profilactica "
            "inicial y Referencia SUS urgente en Ambulancia AMB-01 al Complejo Hospitalario Viedma (3er Nivel)."
        ),
        "recommended_area_code": "C-EMG-01",
        "triggers_red_flag": True,
        "red_flag_code": "MASSIVE_HEMORRHAGE",
        "hud_color": "#991b1b"
    }
}

LESION_FEATURE_COLS = [
    "red_area_ratio",
    "deep_crimson_ratio",
    "deep_to_wound_fraction",
    "erythema_pink_ratio",
    "mild_erythema_ratio",
    "erythema_component_count",
    "erythema_dispersion",
    "purulent_pus_ratio",
    "pus_halo_product",
    "ecchymosis_ratio",
    "burn_orange_ratio",
    "blister_sheen_ratio",
    "edge_density",
    "interior_edge_sharpness",
    "boundary_gradient_ratio",
    "angular_dispersion",
    "line_count",
    "is_radiograph_like",
    "bright_bone_ratio",
    "bone_inside_wound_ratio",
    "dark_bg_ratio",
    "bone_cleft_edge_ratio",
    "joint_axis_offset_norm",
    "joint_angle_deviation_deg",
    "wound_thickness_px",
    "aspect_ratio",
    "contour_solidity",
    "contour_circularity",
    "active_area_ratio",
    "depth_contrast_index",
    "lab_a_mean_diff",
    "lab_b_mean_diff",
]

_vision_model_cache = None
_vision_model_mtime = 0.0


def get_vision_model():
    global _vision_model_cache, _vision_model_mtime
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    model_path = os.path.join(base_dir, "data", "models", "lesion_vision_model_v2.pkl")
    if os.path.exists(model_path):
        try:
            mtime = os.path.getmtime(model_path)
            if _vision_model_cache is not None and mtime == _vision_model_mtime:
                return _vision_model_cache
            _vision_model_cache = joblib.load(model_path)
            _vision_model_mtime = mtime
            return _vision_model_cache
        except Exception:
            pass
    return _vision_model_cache


def reload_vision_model():
    global _vision_model_cache
    _vision_model_cache = None
    return get_vision_model()


def decode_base64_image(data_url):
    if not data_url:
        raise ValueError("No se recibio imagen para analizar.")
    if "," in data_url:
        _, encoded = data_url.split(",", 1)
    else:
        encoded = data_url
    raw_bytes = base64.b64decode(encoded)
    np_arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Formato de imagen invalido o corrupto.")
    return img


def generate_synthetic_lesion_image(preset="corte_superficial", seed=None):
    rng = np.random.default_rng(seed)
    h, w = 360, 480
    img = np.zeros((h, w, 3), dtype=np.uint8)

    if preset == "fractura_osea":
        img[:, :] = (28, 30, 34)
        cv2.rectangle(img, (40, 25), (440, 335), (42, 46, 52), -1)
        pts_upper = np.array([[215, 45], [255, 45], [248, 178], [206, 168]], np.int32)
        pts_lower = np.array([[228, 184], [272, 194], [295, 318], [252, 318]], np.int32)
        cv2.fillPoly(img, [pts_upper], (225, 232, 240))
        cv2.fillPoly(img, [pts_lower], (220, 228, 236))
        cv2.line(img, (202, 174), (275, 190), (20, 22, 25), 5)
        cv2.line(img, (218, 170), (262, 195), (15, 15, 18), 3)
        cv2.circle(img, (242, 182), 38, (75, 85, 110), 2)
        noise = rng.normal(0, 6, (h, w, 3)).astype(np.int16)
        return np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    if preset == "luxacion_dislocacion":
        img[:, :] = (24, 27, 32)
        cv2.rectangle(img, (40, 25), (440, 335), (38, 42, 49), -1)
        pts_socket = np.array([[158, 42], [205, 42], [212, 155], [160, 162]], np.int32)
        cv2.fillPoly(img, [pts_socket], (218, 225, 234))
        cv2.ellipse(img, (186, 160), (28, 12), 0, 0, 180, (212, 220, 230), -1)
        pts_displaced = np.array([[268, 148], [322, 155], [344, 318], [292, 318]], np.int32)
        cv2.fillPoly(img, [pts_displaced], (224, 232, 242))
        cv2.circle(img, (292, 152), 28, (228, 235, 244), -1)
        cv2.ellipse(img, (238, 168), (82, 46), 0, 0, 360, (66, 72, 92), 2)
        noise = rng.normal(0, 5, (h, w, 3)).astype(np.int16)
        return np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    base_b, base_g, base_r = 148, 174, 218
    img[:, :] = (base_b, base_g, base_r)
    for y in range(h):
        shade = int(12 * np.sin(y / 45.0))
        img[y, :, 0] = np.clip(base_b + shade, 0, 255)
        img[y, :, 1] = np.clip(base_g + shade, 0, 255)
        img[y, :, 2] = np.clip(base_r + shade, 0, 255)

    if preset == "corte_superficial":
        cv2.line(img, (150, 175), (330, 192), (85, 95, 215), 7)
        cv2.line(img, (155, 176), (325, 191), (55, 65, 195), 3)
    elif preset == "corte_profundo":
        pts_halo = np.array([[135, 180], [230, 152], [345, 182], [245, 215]], np.int32)
        cv2.fillPoly(img, [pts_halo], (70, 75, 195))
        pts_core = np.array([[150, 180], [235, 162], [330, 182], [240, 202]], np.int32)
        cv2.fillPoly(img, [pts_core], (25, 22, 125))
        cv2.line(img, (155, 181), (322, 182), (15, 12, 85), 6)
    elif preset == "infeccion_purulenta":
        # Halo eritematoso inflamado + foco central de pus amarillento/crema-verdoso
        overlay = img.copy()
        cv2.ellipse(overlay, (240, 182), (105, 76), 5, 0, 360, (82, 92, 214), -1)
        cv2.ellipse(overlay, (240, 182), (72, 52), 5, 0, 360, (66, 76, 196), -1)
        overlay = cv2.GaussianBlur(overlay, (29, 29), 0)
        img = cv2.addWeighted(overlay, 0.86, img, 0.14, 0)
        # Exudado purulento amarillento-crema central
        pus_layer = img.copy()
        cv2.ellipse(pus_layer, (240, 182), (38, 25), 8, 0, 360, (112, 206, 226), -1)
        cv2.ellipse(pus_layer, (236, 180), (24, 15), 8, 0, 360, (142, 228, 240), -1)
        cv2.circle(pus_layer, (262, 190), 10, (124, 214, 232), -1)
        pus_layer = cv2.GaussianBlur(pus_layer, (9, 9), 0)
        img = cv2.addWeighted(pus_layer, 0.90, img, 0.10, 0)
    elif preset == "irritacion_cutanea":
        # Rash / dermatitis dispersa: multiples maculas y papulas rosado-rojizas sin pus ni edema unico tenso
        overlay = img.copy()
        spots = [
            (152, 132, 18, 14), (195, 118, 22, 15), (248, 124, 24, 16), (305, 138, 19, 14),
            (145, 178, 22, 17), (198, 170, 26, 18), (254, 168, 20, 16), (318, 182, 22, 15),
            (168, 226, 20, 15), (222, 218, 24, 17), (282, 225, 21, 15), (332, 212, 17, 13),
            (225, 146, 16, 12), (275, 192, 18, 13), (178, 198, 15, 12),
        ]
        for sx, sy, srx, sry in spots:
            cv2.ellipse(overlay, (sx, sy), (srx, sry), 12, 0, 360, (126, 134, 224), -1)
            cv2.circle(overlay, (sx, sy), max(4, srx // 3), (105, 114, 228), -1)
        overlay = cv2.GaussianBlur(overlay, (13, 13), 0)
        img = cv2.addWeighted(overlay, 0.78, img, 0.22, 0)
    elif preset == "inflamacion_edema":
        overlay = img.copy()
        cv2.ellipse(overlay, (240, 182), (125, 88), 8, 0, 360, (112, 122, 222), -1)
        cv2.ellipse(overlay, (240, 180), (88, 60), 8, 0, 360, (98, 108, 228), -1)
        overlay = cv2.GaussianBlur(overlay, (41, 41), 0)
        img = cv2.addWeighted(overlay, 0.85, img, 0.15, 0)
        sheen = np.zeros_like(img)
        cv2.ellipse(sheen, (226, 164), (42, 20), -10, 0, 360, (245, 245, 250), -1)
        sheen = cv2.GaussianBlur(sheen, (35, 35), 0)
        img = np.clip(img.astype(np.int16) + (sheen.astype(np.int16) // 4), 0, 255).astype(np.uint8)
    elif preset == "hematoma_contusion":
        overlay = img.copy()
        cv2.ellipse(overlay, (242, 184), (105, 74), -12, 0, 360, (148, 106, 122), -1)
        cv2.ellipse(overlay, (238, 182), (68, 46), -12, 0, 360, (132, 74, 88), -1)
        cv2.ellipse(overlay, (254, 192), (42, 28), 10, 0, 360, (112, 62, 68), -1)
        overlay = cv2.GaussianBlur(overlay, (35, 35), 0)
        img = cv2.addWeighted(overlay, 0.88, img, 0.12, 0)
    elif preset == "quemadura_termica":
        overlay = img.copy()
        cv2.ellipse(overlay, (240, 180), (118, 80), 5, 0, 360, (68, 125, 238), -1)
        cv2.ellipse(overlay, (238, 180), (85, 55), 5, 0, 360, (52, 108, 244), -1)
        overlay = cv2.GaussianBlur(overlay, (25, 25), 0)
        img = cv2.addWeighted(overlay, 0.86, img, 0.14, 0)
        cv2.ellipse(img, (224, 174), (28, 18), 12, 0, 360, (185, 212, 242), -1)
        cv2.ellipse(img, (218, 169), (14, 7), 12, 0, 360, (245, 248, 252), -1)
        cv2.ellipse(img, (272, 192), (18, 12), -8, 0, 360, (182, 206, 238), -1)
        cv2.ellipse(img, (268, 188), (8, 4), -8, 0, 360, (242, 246, 250), -1)
    elif preset == "fractura_expuesta":
        pts_bruise = np.array([[110, 130], [370, 120], [385, 245], [125, 250]], np.int32)
        cv2.fillPoly(img, [pts_bruise], (125, 110, 155))
        pts_wound = np.array([[155, 175], [245, 148], [335, 188], [240, 218]], np.int32)
        cv2.fillPoly(img, [pts_wound], (22, 20, 130))
        pts_bone = np.array([[225, 172], [262, 165], [255, 192], [218, 190]], np.int32)
        cv2.fillPoly(img, [pts_bone], (225, 230, 240))
        cv2.line(img, (140, 145), (345, 220), (35, 30, 145), 5)

    noise = rng.normal(0, 4, (h, w, 3)).astype(np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return img


def _compute_half_axis_angle(mask_half):
    pts = np.column_stack(np.where(mask_half > 0))
    if len(pts) < 20:
        return None
    xy = pts[:, ::-1].astype(np.float32)
    mean = np.mean(xy, axis=0)
    centered = xy - mean
    cov = np.cov(centered.T)
    if cov.shape != (2, 2):
        return None
    eigvals, eigvecs = np.linalg.eigh(cov)
    principal = eigvecs[:, np.argmax(eigvals)]
    ang = abs(np.degrees(np.arctan2(principal[1], principal[0]))) % 180.0
    return float(ang)


def extract_lesion_features(bgr_img):
    resized = cv2.resize(bgr_img, (480, 360))
    blurred = cv2.GaussianBlur(resized, (5, 5), 0)

    hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(blurred, cv2.COLOR_BGR2LAB)
    gray = cv2.cvtColor(blurred, cv2.COLOR_BGR2GRAY)

    h_frame, w_frame = gray.shape
    rx1, ry1 = int(w_frame * 0.12), int(h_frame * 0.12)
    rx2, ry2 = int(w_frame * 0.88), int(h_frame * 0.88)

    roi_hsv = hsv[ry1:ry2, rx1:rx2]
    roi_lab = lab[ry1:ry2, rx1:rx2]
    roi_gray = gray[ry1:ry2, rx1:rx2]
    roi_h, roi_w = roi_gray.shape
    roi_area = float(roi_h * roi_w)

    a_channel = roi_lab[:, :, 1]
    b_channel = roi_lab[:, :, 2]
    l_channel = roi_lab[:, :, 0]
    l_f = l_channel.astype(np.float32)
    a_f = a_channel.astype(np.float32)
    b_f = b_channel.astype(np.float32)

    # Deteccion temprana de radiografia acromatica real o sintetica
    p90_sat = float(np.percentile(roi_hsv[:, :, 1], 90))
    p92_gray = float(np.percentile(roi_gray, 92))
    dark_bg_ratio = float(np.count_nonzero(roi_gray < 65)) / roi_area
    raw_bright_achrom = ((roi_gray > 192) & (roi_hsv[:, :, 1] < 36)).astype(np.uint8) * 255
    raw_bright_ratio = float(np.count_nonzero(raw_bright_achrom)) / roi_area
    is_radiograph_like = (
        (raw_bright_ratio > 0.03 and dark_bg_ratio > 0.35 and p90_sat < 42.0)
        or (p90_sat < 28.0 and dark_bg_ratio > 0.20 and p92_gray > 125.0)
    )

    # Mascara de tejido/piel (excluye sabanas blancas hospitalarias y bordes oscuros de letterbox)
    tissue_mask = (roi_hsv[:, :, 1] >= 26) & (roi_gray >= 40) & (roi_gray <= 238)
    has_tissue_baseline = (not is_radiograph_like) and (np.count_nonzero(tissue_mask) >= 250)
    if has_tissue_baseline:
        med_l = float(np.median(l_f[tissue_mask]))
        med_a = float(np.median(a_f[tissue_mask]))
        med_b = float(np.median(b_f[tissue_mask]))
    else:
        med_l, med_a, med_b = 165.0, 142.0, 148.0

    # 1. Sangre roja activa / herida abierta
    lower_red1 = np.array([0, 130, 30], dtype=np.uint8)
    upper_red1 = np.array([10, 255, 240], dtype=np.uint8)
    lower_red2 = np.array([165, 120, 30], dtype=np.uint8)
    upper_red2 = np.array([180, 255, 240], dtype=np.uint8)
    red_mask = cv2.bitwise_or(
        cv2.inRange(roi_hsv, lower_red1, upper_red1),
        cv2.inRange(roi_hsv, lower_red2, upper_red2)
    )
    lab_red_thr = max(160, int(round(med_a + 15))) if has_tissue_baseline else 160
    lab_red_mask = cv2.inRange(a_channel, min(245, lab_red_thr), 255)
    combined_wound_mask = cv2.bitwise_or(red_mask, lab_red_mask)
    kernel = np.ones((5, 5), np.uint8)
    combined_wound_mask = cv2.morphologyEx(combined_wound_mask, cv2.MORPH_CLOSE, kernel)

    # 2. Rojo oscuro / plano muscular / coagulo profundo
    deep_dark_red1 = cv2.inRange(roi_hsv, np.array([0, 145, 10], dtype=np.uint8), np.array([6, 255, 132], dtype=np.uint8))
    deep_dark_red2 = cv2.inRange(roi_hsv, np.array([168, 145, 10], dtype=np.uint8), np.array([180, 255, 132], dtype=np.uint8))
    deep_lab_mask = cv2.bitwise_and(cv2.inRange(a_channel, 166, 255), cv2.inRange(l_channel, 5, 114))
    deep_mask = cv2.bitwise_or(cv2.bitwise_or(deep_dark_red1, deep_dark_red2), deep_lab_mask)

    # 3. Eritema inflamatorio / edema vs irritacion leve dispersa
    erythema_hsv1 = cv2.inRange(roi_hsv, np.array([0, 75, 125], dtype=np.uint8), np.array([12, 138, 255], dtype=np.uint8))
    erythema_hsv2 = cv2.inRange(roi_hsv, np.array([160, 75, 125], dtype=np.uint8), np.array([180, 138, 255], dtype=np.uint8))
    erythema_lab = cv2.bitwise_and(cv2.inRange(a_channel, 144, 162), cv2.inRange(l_channel, 118, 225))
    erythema_raw = cv2.bitwise_or(cv2.bitwise_or(erythema_hsv1, erythema_hsv2), erythema_lab)
    erythema_mask = cv2.bitwise_and(erythema_raw, cv2.bitwise_not(deep_mask))

    mild_ery_hsv1 = cv2.inRange(roi_hsv, np.array([0, 62, 145], dtype=np.uint8), np.array([12, 118, 255], dtype=np.uint8))
    mild_ery_hsv2 = cv2.inRange(roi_hsv, np.array([162, 62, 145], dtype=np.uint8), np.array([180, 118, 255], dtype=np.uint8))
    mild_ery_lab = cv2.bitwise_and(cv2.inRange(a_channel, 140, 155), cv2.inRange(l_channel, 128, 232))
    mild_ery_mask = cv2.bitwise_or(cv2.bitwise_or(mild_ery_hsv1, mild_ery_hsv2), mild_ery_lab)

    # Componentes y dispersion espacial del eritema (clave para separar rash/irritacion de edema unico)
    ery_union = cv2.bitwise_or(erythema_mask, mild_ery_mask)
    num_labels, _, stats, _ = cv2.connectedComponentsWithStats(ery_union, connectivity=8)
    erythema_component_count = 0
    if num_labels > 1:
        for lbl in range(1, num_labels):
            if stats[lbl, cv2.CC_STAT_AREA] >= 25:
                erythema_component_count += 1

    ery_pts = np.column_stack(np.where(ery_union > 0))
    if len(ery_pts) >= 25:
        erythema_dispersion = float(np.std(ery_pts[:, 0]) + np.std(ery_pts[:, 1])) / float(max(1, roi_h + roi_w))
    else:
        erythema_dispersion = 0.0

    # 4. Exudado purulento (pus amarillento / crema / verdoso dentro o rodeado de inflamacion)
    pus_hsv = cv2.inRange(
        roi_hsv,
        np.array([19, 48, 125], dtype=np.uint8),
        np.array([46, 225, 248], dtype=np.uint8)
    )
    pus_lab = cv2.bitwise_and(cv2.inRange(b_channel, 144, 255), cv2.inRange(a_channel, 100, 138))
    purulent_pus_mask = cv2.bitwise_and(pus_hsv, pus_lab)

    # 5. Equimosis / Hematoma (violaceo, azulado, purpura y moreton real sobre piel calida)
    ecchymosis_hsv = cv2.inRange(
        roi_hsv,
        np.array([104, 42, 52], dtype=np.uint8),
        np.array([162, 225, 200], dtype=np.uint8)
    )
    ecchymosis_lab = cv2.bitwise_and(cv2.inRange(b_channel, 80, 124), cv2.inRange(l_channel, 55, 175))
    ecchymosis_mask = cv2.bitwise_or(ecchymosis_hsv, ecchymosis_lab)
    if has_tissue_baseline:
        dl = l_f - med_l
        da = a_f - med_a
        db = b_f - med_b
        plum_core = (tissue_mask & (dl < -10.0) & (db < -4.0) & (da > 1.0) & ((da - db) > 9.5)).astype(np.uint8) * 255
        plum_core = cv2.morphologyEx(plum_core, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        if np.count_nonzero(plum_core) >= 40:
            plum_zone = cv2.dilate(plum_core, np.ones((15, 15), np.uint8), iterations=1)
            bruise_halo = (tissue_mask & (dl < -7.5) & (db < -2.5)).astype(np.uint8) * 255
            rel_bruise_mask = cv2.bitwise_or(plum_core, cv2.bitwise_and(bruise_halo, plum_zone))
            rel_bruise_mask = cv2.morphologyEx(rel_bruise_mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
            ecchymosis_mask = cv2.bitwise_or(ecchymosis_mask, rel_bruise_mask)

    # 6. Quemadura termica (eritema salmon/anaranjado-rojo intenso relativo a piel sana + flictenas brillantes)
    burn_hsv = cv2.inRange(
        roi_hsv,
        np.array([3, 118, 130], dtype=np.uint8),
        np.array([20, 255, 255], dtype=np.uint8)
    )
    if has_tissue_baseline:
        dl = l_f - med_l
        da = a_f - med_a
        db = b_f - med_b
        rel_burn_lab = (tissue_mask & (da > 11.0) & (db >= -4.5) & (dl > -32.0)).astype(np.uint8) * 255
        burn_hsv_filtered = cv2.bitwise_and(burn_hsv, (da > 7.5).astype(np.uint8) * 255)
        burn_raw = cv2.bitwise_or(burn_hsv_filtered, rel_burn_lab)
    else:
        burn_lab = cv2.bitwise_and(
            cv2.inRange(b_channel, 133, 255),
            cv2.inRange(a_channel, 148, 255)
        )
        burn_raw = cv2.bitwise_or(burn_hsv, burn_lab)
    burn_orange_mask = cv2.bitwise_and(
        cv2.morphologyEx(burn_raw, cv2.MORPH_CLOSE, kernel),
        cv2.bitwise_not(deep_mask)
    )
    burn_ery_zone = cv2.dilate(
        burn_orange_mask if np.count_nonzero(burn_orange_mask) > 80 else cv2.bitwise_or(burn_orange_mask, erythema_mask),
        np.ones((15, 15), np.uint8),
        iterations=1
    )
    blister_sheen_raw = cv2.inRange(
        roi_hsv,
        np.array([0, 0, 198], dtype=np.uint8),
        np.array([180, 72, 255], dtype=np.uint8)
    )
    if has_tissue_baseline:
        blister_local_peak = ((l_f > med_l + 14.0) & (roi_hsv[:, :, 1] < 95)).astype(np.uint8) * 255
        blister_sheen_raw = cv2.bitwise_or(blister_sheen_raw, blister_local_peak)
    blister_sheen_mask = cv2.bitwise_and(blister_sheen_raw, burn_ery_zone)

    # 7. Analisis de bordes, Hough y radiografias / estructura osteoarticular
    edges = cv2.Canny(roi_gray, 45, 135)
    edge_density = float(np.count_nonzero(edges)) / roi_area

    lines = cv2.HoughLinesP(edges, 1, np.pi / 180.0, threshold=28, minLineLength=24, maxLineGap=10)
    angles = []
    if lines is not None:
        for line in lines[:40]:
            coords = np.asarray(line).flatten()
            if len(coords) >= 4:
                x1, y1, x2, y2 = coords[:4]
                ang = np.degrees(np.arctan2(y2 - y1, x2 - x1)) % 180.0
                angles.append(ang)

    angular_dispersion = float(np.std(angles)) if len(angles) >= 2 else 0.0
    line_count = len(angles)

    if is_radiograph_like:
        bone_thr = min(192, max(118, int(np.percentile(roi_gray, 74))))
        achromatic_bone_mask = ((roi_gray >= bone_thr) & (roi_hsv[:, :, 1] < 38)).astype(np.uint8) * 255
        achromatic_bone_mask = cv2.morphologyEx(achromatic_bone_mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    else:
        # Filtrar sabanas blancas de fondo conectadas a los bordes del ROI
        achromatic_bone_mask = np.zeros_like(raw_bright_achrom)
        n_cc, cc_lbl, cc_stats, _ = cv2.connectedComponentsWithStats(raw_bright_achrom, connectivity=8)
        for idx_cc in range(1, n_cc):
            cx_b, cy_b, cw_b, ch_b, c_area = cc_stats[idx_cc]
            touches_border = (cx_b <= 2) or (cy_b <= 2) or (cx_b + cw_b >= roi_w - 2) or (cy_b + ch_b >= roi_h - 2)
            if (not touches_border) and (12 <= c_area <= int(roi_area * 0.12)):
                achromatic_bone_mask[cc_lbl == idx_cc] = 255

    bright_bone_ratio = float(np.count_nonzero(achromatic_bone_mask)) / roi_area

    bone_cleft_edge_ratio = 0.0
    joint_axis_offset_norm = 0.0
    joint_angle_deviation_deg = 0.0

    struct_mask = achromatic_bone_mask if is_radiograph_like else None
    if struct_mask is not None and np.count_nonzero(struct_mask) > 80:
        bx_s, by_s, bw_s, bh_s = cv2.boundingRect(struct_mask)
        if bw_s > 10 and bh_s > 10:
            bone_edges = edges[by_s:by_s + bh_s, bx_s:bx_s + bw_s]
            bone_cleft_edge_ratio = float(np.count_nonzero(bone_edges)) / float(max(1, bw_s * bh_s))

        mid_y = by_s + (bh_s // 2)
        upper_half = struct_mask[by_s:mid_y, :]
        lower_half = struct_mask[mid_y:by_s + bh_s, :]
        u_pts = np.column_stack(np.where(upper_half > 0))
        l_pts = np.column_stack(np.where(lower_half > 0))
        if len(u_pts) >= 15 and len(l_pts) >= 15:
            u_cx = float(np.mean(u_pts[:, 1]))
            l_cx = float(np.mean(l_pts[:, 1]))
            joint_axis_offset_norm = abs(u_cx - l_cx) / float(max(1, roi_w))
            u_ang = _compute_half_axis_angle(upper_half)
            l_ang = _compute_half_axis_angle(lower_half)
            if u_ang is not None and l_ang is not None:
                diff = abs(u_ang - l_ang)
                joint_angle_deviation_deg = min(diff, 180.0 - diff)

    red_area_ratio = float(np.count_nonzero(combined_wound_mask)) / roi_area
    deep_crimson_ratio = float(np.count_nonzero(deep_mask)) / roi_area
    erythema_pink_ratio = float(np.count_nonzero(erythema_mask)) / roi_area
    mild_erythema_ratio = float(np.count_nonzero(mild_ery_mask)) / roi_area
    purulent_pus_ratio = 0.0 if is_radiograph_like else float(np.count_nonzero(purulent_pus_mask)) / roi_area
    pus_halo_product = purulent_pus_ratio * (erythema_pink_ratio + red_area_ratio) * 100.0
    ecchymosis_ratio = float(np.count_nonzero(ecchymosis_mask)) / roi_area
    burn_orange_ratio = float(np.count_nonzero(burn_orange_mask)) / roi_area
    blister_sheen_ratio = 0.0 if is_radiograph_like else float(np.count_nonzero(blister_sheen_mask)) / roi_area

    bone_inside_wound_ratio = 0.0
    if (not is_radiograph_like) and deep_crimson_ratio >= 0.015:
        k25 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))
        wound_enclosure = cv2.morphologyEx(deep_mask, cv2.MORPH_CLOSE, k25)
        wound_enclosure[:4, :] = 0
        wound_enclosure[-4:, :] = 0
        wound_enclosure[:, :4] = 0
        wound_enclosure[:, -4:] = 0
        bone_in_wound = cv2.bitwise_and(achromatic_bone_mask, wound_enclosure)
        bone_inside_wound_ratio = float(np.count_nonzero(bone_in_wound)) / roi_area

    wound_pixels_total = max(1, np.count_nonzero(combined_wound_mask))
    deep_to_wound_fraction = float(np.count_nonzero(deep_mask)) / float(wound_pixels_total)

    if is_radiograph_like and np.count_nonzero(achromatic_bone_mask) > 60:
        active_mask = achromatic_bone_mask
    elif np.count_nonzero(purulent_pus_mask) > 60 and (erythema_pink_ratio > 0.015 or red_area_ratio > 0.008):
        active_mask = cv2.bitwise_or(purulent_pus_mask, cv2.bitwise_or(erythema_mask, combined_wound_mask))
    elif np.count_nonzero(ecchymosis_mask) > 120 and deep_crimson_ratio < 0.008 and np.count_nonzero(ecchymosis_mask) > np.count_nonzero(combined_wound_mask):
        active_mask = ecchymosis_mask
    elif np.count_nonzero(burn_orange_mask) > 160 and deep_crimson_ratio < 0.006 and np.count_nonzero(burn_orange_mask) >= np.count_nonzero(combined_wound_mask) * 0.75:
        active_mask = burn_orange_mask
    elif np.count_nonzero(combined_wound_mask) > 60:
        active_mask = combined_wound_mask
    elif np.count_nonzero(burn_orange_mask) > 80:
        active_mask = burn_orange_mask
    elif np.count_nonzero(ecchymosis_mask) > 80:
        active_mask = ecchymosis_mask
    elif np.count_nonzero(ery_union) > 80:
        active_mask = ery_union
    else:
        active_mask = cv2.dilate(edges, kernel, iterations=1)

    active_area_ratio = float(np.count_nonzero(active_mask)) / roi_area

    contours, _ = cv2.findContours(active_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    bbox = [int(w_frame * 0.28), int(h_frame * 0.25), int(w_frame * 0.44), int(h_frame * 0.45)]
    contour_points = []
    wound_thickness_px = 4.0
    estimated_area_cm2 = 1.2
    aspect_ratio = 1.5
    contour_solidity = 0.7
    contour_circularity = 0.5
    interior_edge_sharpness = 0.0
    boundary_gradient_ratio = 0.0

    if contours:
        largest = max(contours, key=cv2.contourArea)
        area_px = cv2.contourArea(largest)
        if area_px > 25:
            bx, by, bw, bh = cv2.boundingRect(largest)
            bbox = [
                max(10, rx1 + bx - 12),
                max(10, ry1 + by - 12),
                min(w_frame - 20, bw + 24),
                min(h_frame - 20, bh + 24)
            ]
            wound_thickness_px = float(min(bw, bh))
            aspect_ratio = float(max(bw, bh)) / float(max(1, min(bw, bh)))
            estimated_area_cm2 = round(max(0.4, (area_px / roi_area) * 48.0), 1)

            hull = cv2.convexHull(largest)
            hull_area = cv2.contourArea(hull)
            contour_solidity = float(area_px / hull_area) if hull_area > 0 else 0.7

            perimeter = cv2.arcLength(largest, True)
            contour_circularity = float((4.0 * np.pi * area_px) / (perimeter * perimeter)) if perimeter > 0 else 0.5

            pad_x1 = max(0, bx - 6)
            pad_y1 = max(0, by - 6)
            pad_x2 = min(roi_w, bx + bw + 6)
            pad_y2 = min(roi_h, by + bh + 6)
            patch_gray = roi_gray[pad_y1:pad_y2, pad_x1:pad_x2]
            if patch_gray.size > 16:
                lap = cv2.Laplacian(patch_gray, cv2.CV_32F)
                interior_edge_sharpness = float(np.mean(np.abs(lap))) / 25.0

                gx = cv2.Sobel(patch_gray, cv2.CV_32F, 1, 0, ksize=3)
                gy = cv2.Sobel(patch_gray, cv2.CV_32F, 0, 1, ksize=3)
                grad_mag = np.sqrt(gx * gx + gy * gy)
                boundary_gradient_ratio = float(np.percentile(grad_mag, 90)) / 100.0

            epsilon = 0.02 * perimeter if perimeter > 0 else 2.0
            approx = cv2.approxPolyDP(largest, epsilon, True)
            for pt in approx[:24]:
                contour_points.append([int(rx1 + pt[0][0]), int(ry1 + pt[0][1])])

    if not is_radiograph_like and np.count_nonzero(active_mask) > 80:
        bx_a, by_a, bw_a, bh_a = cv2.boundingRect(active_mask)
        if bh_a > 20:
            mid_ya = by_a + (bh_a // 2)
            u_p = np.column_stack(np.where(active_mask[by_a:mid_ya, :] > 0))
            l_p = np.column_stack(np.where(active_mask[mid_ya:by_a + bh_a, :] > 0))
            if len(u_p) >= 12 and len(l_p) >= 12:
                joint_axis_offset_norm = abs(float(np.mean(u_p[:, 1])) - float(np.mean(l_p[:, 1]))) / float(max(1, roi_w))

    bg_mask = (tissue_mask & (active_mask == 0)) if has_tissue_baseline else (active_mask == 0)
    if np.count_nonzero(active_mask) > 20 and np.count_nonzero(bg_mask) > 20:
        inside_l = float(np.mean(l_f[active_mask > 0]))
        outside_l = float(np.mean(l_f[bg_mask]))
        depth_contrast_index = max(0.0, round((outside_l - inside_l) / 255.0, 3))
        lab_a_mean_diff = round((float(np.mean(a_f[active_mask > 0])) - float(np.mean(a_f[bg_mask]))) / 128.0, 4)
        lab_b_mean_diff = round((float(np.mean(b_f[active_mask > 0])) - float(np.mean(b_f[bg_mask]))) / 128.0, 4)
    else:
        depth_contrast_index = round(min(1.0, edge_density * 3.2), 3)
        lab_a_mean_diff = 0.0
        lab_b_mean_diff = 0.0

    return {
        "red_area_ratio": round(red_area_ratio, 4),
        "deep_crimson_ratio": round(deep_crimson_ratio, 4),
        "deep_to_wound_fraction": round(deep_to_wound_fraction, 4),
        "erythema_pink_ratio": round(erythema_pink_ratio, 4),
        "mild_erythema_ratio": round(mild_erythema_ratio, 4),
        "erythema_component_count": int(erythema_component_count),
        "erythema_dispersion": round(erythema_dispersion, 4),
        "purulent_pus_ratio": round(purulent_pus_ratio, 4),
        "pus_halo_product": round(pus_halo_product, 4),
        "ecchymosis_ratio": round(ecchymosis_ratio, 4),
        "burn_orange_ratio": round(burn_orange_ratio, 4),
        "blister_sheen_ratio": round(blister_sheen_ratio, 4),
        "edge_density": round(edge_density, 4),
        "interior_edge_sharpness": round(interior_edge_sharpness, 4),
        "boundary_gradient_ratio": round(boundary_gradient_ratio, 4),
        "angular_dispersion": round(angular_dispersion, 2),
        "line_count": line_count,
        "is_radiograph_like": bool(is_radiograph_like),
        "bright_bone_ratio": round(bright_bone_ratio, 4),
        "bone_inside_wound_ratio": round(bone_inside_wound_ratio, 4),
        "dark_bg_ratio": round(dark_bg_ratio, 4),
        "bone_cleft_edge_ratio": round(bone_cleft_edge_ratio, 4),
        "joint_axis_offset_norm": round(joint_axis_offset_norm, 4),
        "joint_angle_deviation_deg": round(joint_angle_deviation_deg, 2),
        "wound_thickness_px": round(wound_thickness_px, 1),
        "aspect_ratio": round(aspect_ratio, 3),
        "contour_solidity": round(contour_solidity, 4),
        "contour_circularity": round(contour_circularity, 4),
        "active_area_ratio": round(active_area_ratio, 4),
        "depth_contrast_index": depth_contrast_index,
        "lab_a_mean_diff": lab_a_mean_diff,
        "lab_b_mean_diff": lab_b_mean_diff,
        "estimated_area_cm2": estimated_area_cm2,
        "bbox": bbox,
        "contour_points": contour_points,
    }


def _features_to_vector(features):
    return np.array([[
        float(1.0 if features[col] is True else (0.0 if features[col] is False else features[col]))
        for col in LESION_FEATURE_COLS
    ]], dtype=float)


def _heuristic_classify(features):
    red_r = features["red_area_ratio"]
    deep_r = features["deep_crimson_ratio"]
    deep_frac = features["deep_to_wound_fraction"]
    depth_idx = features["depth_contrast_index"]
    is_rx = features["is_radiograph_like"]
    ecch_r = features["ecchymosis_ratio"]
    ery_r = features["erythema_pink_ratio"]
    pus_r = features["purulent_pus_ratio"]
    ery_cnt = features["erythema_component_count"]
    burn_r = features["burn_orange_ratio"]
    blister_r = features["blister_sheen_ratio"]
    ang_disp = features["angular_dispersion"]
    bone_r = features["bright_bone_ratio"]
    bone_in_wound = features.get("bone_inside_wound_ratio", 0.0)
    thickness = features["wound_thickness_px"]
    joint_off = features["joint_axis_offset_norm"]
    bone_cleft = features["bone_cleft_edge_ratio"]
    b_diff = features["lab_b_mean_diff"]

    if is_rx:
        if joint_off >= 0.14 and bone_cleft < 0.085:
            return "luxacion_dislocacion", 91.5
        return "fractura_osea", min(96.5, 84.0 + features["edge_density"] * 120.0 + min(8.0, features["line_count"] * 0.5))
    if bone_in_wound >= 0.0025 and deep_r >= 0.018 and deep_frac >= 0.20:
        return "fractura_expuesta", min(95.8, 85.0 + (red_r + deep_r) * 110.0)
    if pus_r >= 0.008 and (ery_r >= 0.012 or red_r >= 0.006):
        return "infeccion_purulenta", min(94.2, 82.0 + pus_r * 180.0)
    if burn_r >= 0.03 and (blister_r >= 0.004 or b_diff >= 0.05) and deep_frac < 0.22 and pus_r < 0.015:
        return "quemadura_termica", min(93.8, 82.0 + burn_r * 110.0)
    if (deep_r >= 0.012) or (red_r >= 0.032 and (deep_frac >= 0.25 or depth_idx >= 0.14 or thickness >= 26.0)):
        return "corte_profundo", min(96.4, 83.5 + deep_frac * 22.0 + depth_idx * 35.0)
    if ecch_r >= 0.045 and red_r < 0.015 and b_diff < -0.02:
        return "hematoma_contusion", min(93.2, 81.5 + ecch_r * 85.0)
    if ery_cnt >= 4 and (ery_r >= 0.02 or features["mild_erythema_ratio"] >= 0.02) and deep_r < 0.005:
        return "irritacion_cutanea", min(91.5, 80.0 + ery_cnt * 1.2)
    if ery_r >= 0.045 and deep_r < 0.006 and features["boundary_gradient_ratio"] < 0.45:
        return "inflamacion_edema", min(92.4, 80.5 + ery_r * 75.0)
    if red_r >= 0.0025:
        return "corte_superficial", min(94.8, 82.0 + red_r * 350.0 + (1.0 - deep_frac) * 8.0)
    if joint_off >= 0.15 or (ang_disp >= 22.0 and features["line_count"] >= 4):
        return "luxacion_dislocacion" if joint_off >= 0.15 else "fractura_osea", 86.2
    if depth_idx >= 0.16:
        return "corte_profundo", 81.4
    return "corte_superficial", 80.6


def _evaluate_bleeding(chosen_key, features):
    red_r = features["red_area_ratio"]
    deep_r = features["deep_crimson_ratio"]

    if chosen_key in ("corte_profundo", "fractura_expuesta") or (deep_r >= 0.010 and red_r >= 0.025):
        return "alto", "Sangrado activo moderado-severo detectado en herida"
    if chosen_key == "corte_superficial":
        return "leve", "Sangrado capilar superficial leve"
    if chosen_key == "quemadura_termica":
        if deep_r >= 0.015:
            return "leve", "Sangrado capilar superficial leve"
        return "ninguno", "Sin sangrado abierto aparente (posible exudado seroso de flictena)"
    if chosen_key == "infeccion_purulenta":
        if deep_r >= 0.003 or red_r >= 0.045:
            return "leve", "Sangrado capilar superficial leve"
        return "ninguno", "Sin sangrado abierto aparente"
    return "ninguno", "Sin sangrado abierto aparente"


def analyze_lesion_image(bgr_img, mode_hint="auto"):
    features = extract_lesion_features(bgr_img)
    model_bundle = get_vision_model()
    top_predictions = []
    model_version = "opencv_heuristica_v1"

    if mode_hint in LESION_CLASSES:
        chosen_key = str(mode_hint)
        confidence = 94.5
        top_predictions = [{
            "code": chosen_key,
            "title_es": LESION_CLASSES[chosen_key]["title_es"],
            "probability": 94.5
        }]
        model_version = "calibracion_asistida"
    elif model_bundle and "model" in model_bundle:
        clf = model_bundle["model"]
        classes = [str(c) for c in model_bundle["classes"]]
        vec = _features_to_vector(features)
        probs = clf.predict_proba(vec)[0]
        ranked = sorted(zip(classes, probs), key=lambda x: x[1], reverse=True)

        chosen_key = str(ranked[0][0])
        best_prob = float(ranked[0][1])
        confidence = max(55.0, min(99.2, best_prob * 100.0))
        model_version = str(model_bundle.get("version", "vision_ensemble_v3"))

        ranked_dict = {str(c): float(p) for c, p in ranked}
        reassigned = False

        # Reglas clinicas de calibracion para fotografias reales y radiografias
        if features["is_radiograph_like"]:
            if features["joint_axis_offset_norm"] >= 0.135 and features["bone_cleft_edge_ratio"] < 0.085:
                if chosen_key != "luxacion_dislocacion":
                    reassigned = True
                chosen_key = "luxacion_dislocacion"
                confidence = max(confidence, 91.5)
            else:
                if chosen_key != "fractura_osea":
                    reassigned = True
                chosen_key = "fractura_osea"
                rx_prob = ranked_dict.get("fractura_osea", 0.0) * 100.0
                confidence = max(confidence, min(95.5, max(rx_prob, 86.0 + features["bone_cleft_edge_ratio"] * 45.0)))
        elif (
            features["bone_inside_wound_ratio"] >= 0.003
            and features["deep_crimson_ratio"] >= 0.02
            and features["deep_to_wound_fraction"] >= 0.22
            and features["depth_contrast_index"] >= 0.12
        ):
            if chosen_key != "fractura_expuesta":
                reassigned = True
            chosen_key = "fractura_expuesta"
            confidence = max(confidence, 92.5)
        elif (
            features["ecchymosis_ratio"] >= 0.015
            and features["deep_crimson_ratio"] < 0.008
            and features["purulent_pus_ratio"] < 0.006
            and features["lab_b_mean_diff"] <= -0.02
            and features["ecchymosis_ratio"] >= features["burn_orange_ratio"] * 0.85
        ):
            if chosen_key != "hematoma_contusion":
                reassigned = True
            chosen_key = "hematoma_contusion"
            bruise_prob = ranked_dict.get("hematoma_contusion", 0.0) * 100.0
            confidence = max(confidence, min(94.0, max(bruise_prob, 83.5 + features["ecchymosis_ratio"] * 85.0)))
        elif (
            features["burn_orange_ratio"] >= 0.035
            and (features["blister_sheen_ratio"] >= 0.0015 or features["lab_b_mean_diff"] >= 0.015)
            and features["lab_a_mean_diff"] >= 0.075
            and features["deep_crimson_ratio"] < 0.008
            and features["deep_to_wound_fraction"] < 0.20
            and features["purulent_pus_ratio"] < 0.008
            and features["bone_inside_wound_ratio"] < 0.003
            and not (chosen_key in ("inflamacion_edema", "irritacion_cutanea", "corte_superficial") and best_prob >= 0.65)
        ):
            was_other = (chosen_key != "quemadura_termica")
            chosen_key = "quemadura_termica"
            burn_prob = ranked_dict.get("quemadura_termica", 0.0) * 100.0
            confidence = max(
                confidence,
                min(94.2, max(burn_prob, 84.0 + features["burn_orange_ratio"] * 45.0 + features["blister_sheen_ratio"] * 60.0)),
            )
            reassigned = was_other or confidence > burn_prob + 15.0

        if reassigned and chosen_key in LESION_CLASSES:
            top_predictions.append({
                "code": chosen_key,
                "title_es": LESION_CLASSES[chosen_key]["title_es"],
                "probability": round(float(confidence), 1),
            })

        for cls_code, p in ranked:
            if len(top_predictions) >= 3:
                break
            cls_str = str(cls_code)
            if cls_str in LESION_CLASSES and not any(tp["code"] == cls_str for tp in top_predictions):
                top_predictions.append({
                    "code": cls_str,
                    "title_es": LESION_CLASSES[cls_str]["title_es"],
                    "probability": round(float(p) * 100.0, 1)
                })
    else:
        chosen_key, confidence = _heuristic_classify(features)
        top_predictions = [{
            "code": chosen_key,
            "title_es": LESION_CLASSES[chosen_key]["title_es"],
            "probability": round(float(confidence), 1)
        }]

    cls_meta = LESION_CLASSES[chosen_key]
    bleeding_level, bleeding_status_es = _evaluate_bleeding(chosen_key, features)

    if chosen_key == "corte_superficial":
        est_depth_mm = round(max(0.8, min(2.8, 1.1 + features["depth_contrast_index"] * 5.5)), 1)
    elif chosen_key == "corte_profundo":
        est_depth_mm = round(max(5.2, min(18.5, 5.5 + features["depth_contrast_index"] * 28.0 + features["deep_to_wound_fraction"] * 8.0)), 1)
    elif chosen_key == "fractura_expuesta":
        est_depth_mm = round(max(12.0, 14.5 + features["depth_contrast_index"] * 25.0), 1)
    elif chosen_key == "quemadura_termica":
        est_depth_mm = round(max(0.5, min(2.4, 0.8 + features["burn_orange_ratio"] * 12.0)), 1)
    elif chosen_key == "infeccion_purulenta":
        est_depth_mm = round(max(2.5, min(11.0, 3.2 + features["purulent_pus_ratio"] * 22.0)), 1)
    elif chosen_key == "irritacion_cutanea":
        est_depth_mm = 0.5
    elif chosen_key in ("inflamacion_edema", "hematoma_contusion"):
        est_depth_mm = round(max(2.0, min(9.5, 2.8 + features["active_area_ratio"] * 16.0)), 1)
    else:
        est_depth_mm = 0.0

    return {
        "lesion_code": cls_meta["code"],
        "title_es": cls_meta["title_es"],
        "depth_category_es": cls_meta["depth_category_es"],
        "estimated_depth_mm": est_depth_mm,
        "estimated_area_cm2": features["estimated_area_cm2"],
        "severity_es": cls_meta["severity_es"],
        "confidence_percent": round(float(confidence), 1),
        "suggested_triage_level": cls_meta["suggested_triage_level"],
        "suggested_level_label_es": cls_meta["suggested_level_label_es"],
        "consultation_reason_es": cls_meta["consultation_reason_es"],
        "sarcobamba_protocol_es": cls_meta["sarcobamba_protocol_es"],
        "recommended_area_code": cls_meta["recommended_area_code"],
        "triggers_red_flag": cls_meta["triggers_red_flag"],
        "red_flag_code": cls_meta["red_flag_code"],
        "hud_color": cls_meta["hud_color"],
        "bbox": features["bbox"],
        "contour_points": features["contour_points"],
        "model_version": model_version,
        "top_predictions": top_predictions,
        "bleeding_level": bleeding_level,
        "bleeding_status_es": bleeding_status_es,
        "telemetry": {
            "chromatic_hemorrhage_index": round(features["red_area_ratio"] * 100.0, 2),
            "erythema_inflammation_index": round(features["erythema_pink_ratio"] * 100.0, 2),
            "pus_exudate_index": round(features["purulent_pus_ratio"] * 100.0, 2),
            "irritation_foci_count": features["erythema_component_count"],
            "ecchymosis_bruise_index": round(features["ecchymosis_ratio"] * 100.0, 2),
            "articular_dislocation_index": round(features["joint_axis_offset_norm"] * 100.0, 1),
            "subdermal_depth_index": round(features["depth_contrast_index"] * 100.0, 1),
            "cortical_edge_density": round(features["edge_density"] * 100.0, 2),
            "structural_asymmetry_deg": features["angular_dispersion"],
            "is_radiograph_mode": features["is_radiograph_like"]
        }
    }
