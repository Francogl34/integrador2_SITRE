import csv
import os
import sys
import cv2
import joblib
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier, VotingClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.lesion_vision_engine import (
    LESION_CLASSES,
    LESION_FEATURE_COLS,
    extract_lesion_features,
    generate_synthetic_lesion_image,
)

SKIN_TONES_BGR = [
    (178, 198, 232),
    (148, 174, 218),
    (124, 152, 198),
    (102, 130, 174),
    (82, 108, 148),
    (66, 88, 124),
]


def _make_skin_canvas(rng, h=360, w=480):
    base_b, base_g, base_r = SKIN_TONES_BGR[int(rng.integers(0, len(SKIN_TONES_BGR)))]
    jitter = rng.integers(-10, 11, size=3)
    b = int(np.clip(base_b + jitter[0], 40, 240))
    g = int(np.clip(base_g + jitter[1], 50, 240))
    r = int(np.clip(base_r + jitter[2], 70, 248))

    img = np.zeros((h, w, 3), dtype=np.uint8)
    freq = float(rng.uniform(35.0, 65.0))
    amp = float(rng.uniform(6.0, 16.0))
    phase = float(rng.uniform(0.0, np.pi))
    y_idx = np.arange(h)[:, None]
    shade = (amp * np.sin(y_idx / freq + phase)).astype(np.int16)
    img[:, :, 0] = np.clip(b + shade, 0, 255).astype(np.uint8)
    img[:, :, 1] = np.clip(g + shade, 0, 255).astype(np.uint8)
    img[:, :, 2] = np.clip(r + shade, 0, 255).astype(np.uint8)
    return img, (b, g, r)


def _apply_realistic_camera_framing(img, rng):
    """Simula margenes reales de pared clara, pantalla o sombra de camara sin tapar la lesion central."""
    h, w = img.shape[:2]
    out = img.copy()

    # Margen izquierdo o derecho claro/blanco (pantalla, sabana o pared)
    if rng.random() < 0.70:
        light_val = int(rng.integers(212, 248))
        side_w = int(rng.integers(26, 68))
        if rng.random() < 0.5:
            out[:, :side_w] = (light_val, light_val, max(205, light_val - 4))
        else:
            out[:, w - side_w:] = (light_val, light_val, max(205, light_val - 4))

    # Borde oscuro ocasional (marco de celular, ropa o sombra periferica)
    if rng.random() < 0.65:
        dark_val = int(rng.integers(24, 62))
        strip_w = int(rng.integers(18, 52))
        side = int(rng.integers(0, 4))
        if side == 0:
            out[:, :strip_w] = (dark_val, dark_val + 4, dark_val + 8)
        elif side == 1:
            out[:, w - strip_w:] = (dark_val, dark_val + 4, dark_val + 8)
        elif side == 2:
            out[:strip_w // 2, :] = (dark_val, dark_val + 4, dark_val + 8)
        else:
            out[h - strip_w // 2:, :] = (dark_val, dark_val + 4, dark_val + 8)

    # Margen superior/inferior de sabana clinica blanca (simula fotografia real de extremidad en camilla)
    if rng.random() < 0.55:
        sheet_val = int(rng.integers(208, 244))
        top_band = int(rng.integers(32, 78))
        bot_band = int(rng.integers(32, 78))
        out[:top_band, :] = (sheet_val - 2, sheet_val, sheet_val)
        out[h - bot_band:, :] = (sheet_val - 4, sheet_val - 2, sheet_val - 2)

    return out


def _apply_camera_augmentations(img, rng, allow_framing=True):
    h, w = img.shape[:2]
    aug = _apply_realistic_camera_framing(img, rng) if (allow_framing and rng.random() < 0.35) else img.copy()
    alpha = float(rng.uniform(0.86, 1.14))
    beta = float(rng.uniform(-14.0, 14.0))
    aug = np.clip(aug.astype(np.float32) * alpha + beta, 0, 255).astype(np.uint8)

    if rng.random() < 0.45:
        k = int(rng.choice([3, 5]))
        aug = cv2.GaussianBlur(aug, (k, k), 0)

    sigma = float(rng.uniform(2.0, 8.5))
    noise = rng.normal(0, sigma, (h, w, 3)).astype(np.int16)
    aug = np.clip(aug.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return aug


def render_augmented_sample(cls_name, rng):
    h, w = 360, 480
    cx = int(rng.integers(180, 300))
    cy = int(rng.integers(140, 225))
    ang = float(rng.uniform(-55, 55))

    if cls_name == "corte_superficial":
        img, _ = _make_skin_canvas(rng, h, w)
        if rng.random() < 0.72:
            length = int(rng.integers(90, 220))
            rad = np.radians(ang)
            dx = int(np.cos(rad) * length / 2)
            dy = int(np.sin(rad) * length / 2)
            thick = int(rng.integers(4, 11))
            cv2.line(img, (cx - dx, cy - dy), (cx + dx, cy + dy), (75, 86, 212), thick)
            cv2.line(img, (cx - dx + 3, cy - dy), (cx + dx - 3, cy - dy), (48, 56, 192), max(2, thick // 2))
        else:
            # Raspon / abrasion superficial capilar
            rx = int(rng.integers(32, 62))
            ry = int(rng.integers(16, 30))
            cv2.ellipse(img, (cx, cy), (rx, ry), ang, 0, 360, (82, 92, 212), -1)
            cv2.ellipse(img, (cx, cy), (int(rx * 0.65), int(ry * 0.55)), ang, 0, 360, (66, 74, 198), -1)
        return _apply_camera_augmentations(img, rng)

    if cls_name == "corte_profundo":
        img, _ = _make_skin_canvas(rng, h, w)
        half_len = int(rng.integers(75, 130))
        half_w = int(rng.integers(16, 36))
        rad = np.radians(ang)
        c, s = np.cos(rad), np.sin(rad)

        def rot(px, py):
            return [int(cx + px * c - py * s), int(cy + px * s + py * c)]

        halo = np.array([rot(-half_len - 12, 0), rot(0, -half_w - 10), rot(half_len + 12, 0), rot(0, half_w + 10)], np.int32)
        core = np.array([rot(-half_len, 0), rot(0, -half_w), rot(half_len, 0), rot(0, half_w)], np.int32)
        cv2.fillPoly(img, [halo], (65, 68, 195))
        cv2.fillPoly(img, [core], (24, 20, 122))
        cv2.line(img, tuple(rot(-half_len + 6, 0)), tuple(rot(half_len - 6, 0)), (12, 10, 82), int(rng.integers(4, 8)))
        # Escurrimiento hematico ocasional
        if rng.random() < 0.5:
            cv2.line(img, (cx, cy), (cx + int(rng.integers(-25, 25)), cy + int(rng.integers(35, 85))), (32, 28, 155), int(rng.integers(4, 9)))
        return _apply_camera_augmentations(img, rng)

    if cls_name == "infeccion_purulenta":
        img, _ = _make_skin_canvas(rng, h, w)
        overlay = img.copy()
        rx = int(rng.integers(72, 122))
        ry = int(rng.integers(52, 90))
        # Halo eritematoso intenso de celulitis / infeccion
        cv2.ellipse(overlay, (cx, cy), (rx, ry), ang, 0, 360, (78, 88, 212), -1)
        cv2.ellipse(overlay, (cx, cy), (int(rx * 0.68), int(ry * 0.68)), ang, 0, 360, (62, 72, 194), -1)
        overlay = cv2.GaussianBlur(overlay, (29, 29), 0)
        img = cv2.addWeighted(overlay, 0.85, img, 0.15, 0)
        # Exudado purulento (pus amarillo/crema/verdoso)
        pus_layer = img.copy()
        pus_rx = int(rng.integers(22, 46))
        pus_ry = int(rng.integers(14, 30))
        pus_b = int(rng.integers(95, 138))
        pus_g = int(rng.integers(198, 232))
        pus_r = int(rng.integers(212, 242))
        cv2.ellipse(pus_layer, (cx, cy), (pus_rx, pus_ry), ang, 0, 360, (pus_b, pus_g, pus_r), -1)
        cv2.ellipse(pus_layer, (cx - 3, cy - 2), (max(10, int(pus_rx * 0.6)), max(8, int(pus_ry * 0.6))), ang, 0, 360, (min(255, pus_b + 22), min(255, pus_g + 16), min(255, pus_r + 12)), -1)
        if rng.random() < 0.6:
            cv2.circle(pus_layer, (cx + int(rng.integers(-22, 22)), cy + int(rng.integers(-15, 15))), int(rng.integers(7, 14)), (pus_b + 10, pus_g, pus_r), -1)
        pus_layer = cv2.GaussianBlur(pus_layer, (9, 9), 0)
        img = cv2.addWeighted(pus_layer, 0.90, img, 0.10, 0)
        return _apply_camera_augmentations(img, rng)

    if cls_name == "irritacion_cutanea":
        img, (sb, sg, sr) = _make_skin_canvas(rng, h, w)
        overlay = img.copy()
        n_spots = int(rng.integers(9, 22))
        spread_x = int(rng.integers(80, 145))
        spread_y = int(rng.integers(60, 105))
        ery_b = int(np.clip(sb * 0.80, 48, 165))
        ery_g = int(np.clip(sg * 0.76, 52, 168))
        ery_r = int(np.clip(sr + 20, 148, 240))
        for _ in range(n_spots):
            sx = int(np.clip(cx + rng.integers(-spread_x, spread_x + 1), 65, w - 65))
            sy = int(np.clip(cy + rng.integers(-spread_y, spread_y + 1), 50, h - 50))
            srx = int(rng.integers(10, 26))
            sry = int(rng.integers(8, 20))
            cv2.ellipse(overlay, (sx, sy), (srx, sry), float(rng.uniform(-45, 45)), 0, 360, (ery_b, ery_g, ery_r), -1)
            cv2.circle(overlay, (sx, sy), max(3, srx // 3), (max(40, ery_b - 16), max(45, ery_g - 18), min(244, ery_r + 6)), -1)
        overlay = cv2.GaussianBlur(overlay, (int(rng.choice([11, 13, 15])), int(rng.choice([11, 13, 15]))), 0)
        img = cv2.addWeighted(overlay, float(rng.uniform(0.72, 0.84)), img, 0.28, 0)
        return _apply_camera_augmentations(img, rng)

    if cls_name == "inflamacion_edema":
        img, (sb, sg, sr) = _make_skin_canvas(rng, h, w)
        overlay = img.copy()
        rx = int(rng.integers(85, 145))
        ry = int(rng.integers(58, 105))
        ery_b = int(np.clip(sb * 0.72, 40, 155))
        ery_g = int(np.clip(sg * 0.68, 45, 160))
        ery_r = int(np.clip(sr + 22, 145, 242))
        cv2.ellipse(overlay, (cx, cy), (rx, ry), ang, 0, 360, (ery_b, ery_g, ery_r), -1)
        cv2.ellipse(overlay, (cx, cy), (int(rx * 0.68), int(ry * 0.68)), ang, 0, 360, (max(35, ery_b - 14), max(40, ery_g - 16), min(245, ery_r + 8)), -1)
        k_blur = int(rng.choice([35, 45, 55]))
        overlay = cv2.GaussianBlur(overlay, (k_blur, k_blur), 0)
        img = cv2.addWeighted(overlay, float(rng.uniform(0.78, 0.90)), img, 0.22, 0)
        sheen = np.zeros_like(img)
        cv2.ellipse(sheen, (cx - 12, cy - 16), (int(rx * 0.35), int(ry * 0.22)), ang, 0, 360, (240, 242, 248), -1)
        sheen = cv2.GaussianBlur(sheen, (35, 35), 0)
        img = np.clip(img.astype(np.int16) + (sheen.astype(np.int16) // 4), 0, 255).astype(np.uint8)
        return _apply_camera_augmentations(img, rng)

    if cls_name == "quemadura_termica":
        img, _ = _make_skin_canvas(rng, h, w)
        overlay = img.copy()
        if rng.random() < 0.55:
            # Quemadura escaldada / 2do grado extensa en extremidad (tono salmon-rojo a naranja-rojo + brillo humedo)
            half_w = int(rng.integers(55, 105))
            half_h = int(rng.integers(85, 130))
            pts_burn = np.array([
                [cx - half_w + int(rng.integers(-15, 16)), cy - half_h],
                [cx + half_w + int(rng.integers(-15, 16)), cy - half_h + int(rng.integers(-12, 18))],
                [cx + int(half_w * 0.88), cy + int(half_h * 0.25)],
                [cx + int(half_w * 0.72), cy + half_h],
                [cx - int(half_w * 0.78), cy + half_h - int(rng.integers(0, 18))],
                [cx - half_w, cy + int(rng.integers(-25, 25))],
            ], np.int32)
            burn_b = int(rng.integers(52, 92))
            burn_g = int(rng.integers(95, 135))
            burn_r = int(rng.integers(220, 248))
            cv2.fillPoly(overlay, [pts_burn], (burn_b, burn_g, burn_r))
            cv2.ellipse(overlay, (cx, cy), (int(half_w * 0.62), int(half_h * 0.58)), ang, 0, 360, (max(40, burn_b - 10), max(80, burn_g - 14), min(252, burn_r + 4)), -1)
            overlay = cv2.GaussianBlur(overlay, (17, 17), 0)
            img = cv2.addWeighted(overlay, float(rng.uniform(0.82, 0.92)), img, 0.14, 0)

            # Zonas humedas especulares y borde de piel descamada clara
            n_gloss = int(rng.integers(2, 6))
            for _ in range(n_gloss):
                gx = cx + int(rng.integers(-half_w // 2, half_w // 2))
                gy = cy + int(rng.integers(-half_h // 2, half_h // 2))
                cv2.ellipse(img, (gx, gy), (int(rng.integers(10, 26)), int(rng.integers(6, 15))), ang, 0, 360, (192, 214, 244), -1)
                cv2.ellipse(img, (gx - 2, gy - 2), (int(rng.integers(4, 12)), int(rng.integers(3, 8))), ang, 0, 360, (240, 244, 250), -1)
        else:
            rx = int(rng.integers(75, 130))
            ry = int(rng.integers(55, 95))
            cv2.ellipse(overlay, (cx, cy), (rx, ry), ang, 0, 360, (64, 122, 238), -1)
            cv2.ellipse(overlay, (cx, cy), (int(rx * 0.72), int(ry * 0.72)), ang, 0, 360, (46, 105, 245), -1)
            overlay = cv2.GaussianBlur(overlay, (25, 25), 0)
            img = cv2.addWeighted(overlay, 0.85, img, 0.15, 0)
            if rng.random() < 0.70:
                n_blisters = int(rng.integers(1, 5))
                for _ in range(n_blisters):
                    bx = cx + int(rng.integers(-rx // 2, rx // 2))
                    by = cy + int(rng.integers(-ry // 2, ry // 2))
                    brx = int(rng.integers(12, 30))
                    bry = int(rng.integers(8, 20))
                    cv2.ellipse(img, (bx, by), (brx, bry), ang, 0, 360, (182, 210, 242), -1)
                    cv2.ellipse(img, (bx - 4, by - 3), (max(5, brx // 2), max(3, bry // 2)), ang, 0, 360, (242, 246, 252), -1)
        return _apply_camera_augmentations(img, rng)

    if cls_name == "hematoma_contusion":
        img, _ = _make_skin_canvas(rng, h, w)
        overlay = img.copy()
        rx = int(rng.integers(68, 125))
        ry = int(rng.integers(48, 92))
        cv2.ellipse(overlay, (cx, cy), (rx, ry), ang, 0, 360, (148, 102, 118), -1)
        cv2.ellipse(overlay, (cx - 6, cy - 4), (int(rx * 0.65), int(ry * 0.65)), ang, 0, 360, (132, 70, 84), -1)
        cv2.ellipse(overlay, (cx + 10, cy + 6), (int(rx * 0.4), int(ry * 0.4)), ang + 15, 0, 360, (110, 58, 66), -1)
        overlay = cv2.GaussianBlur(overlay, (35, 35), 0)
        img = cv2.addWeighted(overlay, float(rng.uniform(0.80, 0.92)), img, 0.18, 0)
        return _apply_camera_augmentations(img, rng)

    if cls_name == "luxacion_dislocacion":
        if rng.random() < 0.68:
            img = np.zeros((h, w, 3), dtype=np.uint8)
            bg = int(rng.integers(20, 36))
            img[:, :] = (bg, bg + 2, bg + 6)
            cv2.rectangle(img, (35, 20), (445, 340), (bg + 12, bg + 15, bg + 20), -1)
            shift_dir = int(rng.choice([-1, 1]))
            lat_offset = shift_dir * int(rng.integers(58, 96))
            ux = int(cx - lat_offset * 0.45)
            lx = int(cx + lat_offset * 0.55)
            bone_col = int(rng.integers(210, 238))
            pts_u = np.array([[ux - 24, 38], [ux + 24, 38], [ux + 26, 152], [ux - 26, 156]], np.int32)
            cv2.fillPoly(img, [pts_u], (bone_col, bone_col + 5, bone_col + 10))
            cv2.ellipse(img, (ux, 156), (26, 11), 0, 0, 180, (bone_col - 6, bone_col, bone_col + 6), -1)
            pts_l = np.array([[lx - 26, 145], [lx + 26, 152], [lx + 38, 322], [lx - 14, 322]], np.int32)
            cv2.fillPoly(img, [pts_l], (bone_col + 2, bone_col + 8, bone_col + 12))
            cv2.circle(img, (lx, 150), int(rng.integers(24, 32)), (bone_col + 4, bone_col + 9, bone_col + 14), -1)
            return _apply_camera_augmentations(img, rng, allow_framing=False)
        img = np.zeros((h, w, 3), dtype=np.uint8)
        img[:, :] = (42, 48, 58)
        sb, sg, sr = SKIN_TONES_BGR[int(rng.integers(0, len(SKIN_TONES_BGR)))]
        shift = int(rng.choice([-1, 1])) * int(rng.integers(52, 82))
        pts_top = np.array([[cx - 46 - shift // 2, 20], [cx + 46 - shift // 2, 20], [cx + 50 - shift // 3, 182], [cx - 44 - shift // 3, 182]], np.int32)
        pts_bot = np.array([[cx - 45 + shift // 2, 168], [cx + 52 + shift // 2, 168], [cx + 48 + shift // 2, 340], [cx - 48 + shift // 2, 340]], np.int32)
        cv2.fillPoly(img, [pts_top], (sb, sg, sr))
        cv2.fillPoly(img, [pts_bot], (sb, sg, sr))
        overlay = img.copy()
        cv2.ellipse(overlay, (cx + shift // 6, 175), (68, 42), 0, 0, 360, (max(40, sb - 22), max(45, sg - 28), min(240, sr + 18)), -1)
        overlay = cv2.GaussianBlur(overlay, (31, 31), 0)
        img = cv2.addWeighted(overlay, 0.72, img, 0.28, 0)
        return _apply_camera_augmentations(img, rng, allow_framing=False)

    if cls_name == "fractura_osea":
        img = np.zeros((h, w, 3), dtype=np.uint8)
        bg = int(rng.integers(22, 36))
        img[:, :] = (bg, bg + 2, bg + 6)
        cv2.rectangle(img, (38, 22), (442, 338), (bg + 13, bg + 16, bg + 22), -1)
        bone_col = int(rng.integers(212, 238))
        tilt = int(rng.integers(-22, 25))
        gap_y = int(rng.integers(155, 205))
        pts_u = np.array([[cx - 24, 40], [cx + 18, 40], [cx + 14, gap_y - 4], [cx - 28, gap_y - 10]], np.int32)
        pts_l = np.array([[cx - 14 + tilt // 3, gap_y + 6], [cx + 30 + tilt // 3, gap_y + 12], [cx + 42 + tilt, 322], [cx - 4 + tilt, 322]], np.int32)
        cv2.fillPoly(img, [pts_u], (bone_col, bone_col + 5, bone_col + 10))
        cv2.fillPoly(img, [pts_l], (bone_col - 4, bone_col + 2, bone_col + 8))
        cv2.line(img, (cx - 34, gap_y - 4), (cx + 38, gap_y + 10), (16, 18, 22), int(rng.integers(4, 7)))
        cv2.line(img, (cx - 20, gap_y - 10), (cx + 25, gap_y + 14), (12, 14, 16), 3)
        if rng.random() < 0.7:
            cv2.circle(img, (cx + 2, gap_y), int(rng.integers(30, 44)), (75, 85, 110), 2)
        return _apply_camera_augmentations(img, rng, allow_framing=False)

    # fractura_expuesta
    img, _ = _make_skin_canvas(rng, h, w)
    pts_bruise = np.array([[cx - 130, cy - 52], [cx + 130, cy - 60], [cx + 145, cy + 65], [cx - 115, cy + 70]], np.int32)
    cv2.fillPoly(img, [pts_bruise], (125, 108, 154))
    pts_wound = np.array([[cx - 88, cy - 6], [cx + 5, cy - 34], [cx + 96, cy + 8], [cx, cy + 38]], np.int32)
    cv2.fillPoly(img, [pts_wound], (22, 20, 128))
    pts_bone = np.array([[cx - 18, cy - 8], [cx + 24, cy - 16], [cx + 16, cy + 14], [cx - 22, cy + 12]], np.int32)
    cv2.fillPoly(img, [pts_bone], (224, 230, 240))
    cv2.line(img, (cx - 100, cy - 35), (cx + 105, cy + 40), (34, 28, 142), 5)
    return _apply_camera_augmentations(img, rng)


def build_and_train_vision_model(samples_per_class=420, random_seed=42):
    rng = np.random.default_rng(random_seed)
    classes = list(LESION_CLASSES.keys())

    X_rows = []
    y_labels = []

    print(f"Generando {samples_per_class * len(classes)} imagenes clinicas/radiograficas sinteticas...", flush=True)
    for cls_name in classes:
        for _ in range(max(12, samples_per_class // 20)):
            canonical_img = generate_synthetic_lesion_image(preset=cls_name, seed=int(rng.integers(0, 1_000_000)))
            feats = extract_lesion_features(_apply_camera_augmentations(canonical_img, rng))
            X_rows.append([float(1.0 if feats[c] is True else (0.0 if feats[c] is False else feats[c])) for c in LESION_FEATURE_COLS])
            y_labels.append(cls_name)

        remaining = samples_per_class - max(12, samples_per_class // 20)
        for _ in range(remaining):
            img = render_augmented_sample(cls_name, rng)
            feats = extract_lesion_features(img)
            X_rows.append([float(1.0 if feats[c] is True else (0.0 if feats[c] is False else feats[c])) for c in LESION_FEATURE_COLS])
            y_labels.append(cls_name)

    X = np.array(X_rows, dtype=float)
    y = np.array(y_labels)

    data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "synthetic"))
    models_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "models"))
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(models_dir, exist_ok=True)

    csv_path = os.path.join(data_dir, "lesion_vision_features.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(LESION_FEATURE_COLS + ["lesion_class"])
        for i in range(len(y)):
            writer.writerow(list(X[i]) + [y[i]])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=random_seed, stratify=y
    )

    hgb = HistGradientBoostingClassifier(
        max_iter=180,
        learning_rate=0.08,
        max_depth=6,
        random_state=random_seed
    )
    rf = RandomForestClassifier(
        n_estimators=220,
        max_depth=15,
        min_samples_leaf=2,
        random_state=random_seed,
        n_jobs=-1
    )
    et = ExtraTreesClassifier(
        n_estimators=220,
        max_depth=16,
        random_state=random_seed,
        n_jobs=-1
    )
    mlp = Pipeline([
        ("scaler", StandardScaler()),
        ("mlp", MLPClassifier(hidden_layer_sizes=(96, 48), max_iter=450, random_state=random_seed, early_stopping=True))
    ])

    ensemble = VotingClassifier(
        estimators=[
            ("hgb", hgb),
            ("rf", rf),
            ("et", et),
            ("mlp", mlp)
        ],
        voting="soft",
        weights=[2, 2, 1, 1]
    )

    print("Entrenando ensamble ML de 10 clases...", flush=True)
    ensemble.fit(X_train, y_train)

    y_pred = ensemble.predict(X_test)
    test_acc = float(accuracy_score(y_test, y_pred))

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=random_seed)
    cv_scores = cross_val_score(ensemble, X_train, y_train, cv=cv, scoring="accuracy")

    preset_checks = {}
    for cls_name in classes:
        canon = generate_synthetic_lesion_image(preset=cls_name, seed=123)
        feats = extract_lesion_features(canon)
        vec = np.array([[float(1.0 if feats[c] is True else (0.0 if feats[c] is False else feats[c])) for c in LESION_FEATURE_COLS]], dtype=float)
        pred_cls = str(ensemble.predict(vec)[0])
        pred_prob = float(np.max(ensemble.predict_proba(vec)[0])) * 100.0
        preset_checks[cls_name] = (pred_cls, round(pred_prob, 1))

    model_path = os.path.join(models_dir, "lesion_vision_model_v2.pkl")
    joblib.dump({
        "model": ensemble,
        "feature_cols": LESION_FEATURE_COLS,
        "classes": [str(c) for c in ensemble.classes_],
        "version": "vision_ensemble_v4",
        "test_accuracy": round(test_acc, 4),
        "cv_accuracy_mean": round(float(np.mean(cv_scores)), 4),
        "n_samples": len(y)
    }, model_path, compress=3)

    report_path = os.path.join(models_dir, "lesion_vision_report.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("REPORTE DE ENTRENAMIENTO - IA DE VISION COMPUTACIONAL DE LESIONES (SITRE v4 - 10 CLASES)\n")
        f.write("Arquitectura: Soft-Voting Ensemble (HistGradientBoosting + RandomForest + ExtraTrees + MLP)\n")
        f.write(f"Muestras Totales Extraidas con OpenCV: {len(y)} ({samples_per_class} por clase x {len(classes)} clases)\n")
        f.write(f"Vector de Caracteristicas: {len(LESION_FEATURE_COLS)} descriptores HSV/LAB/Canny/Hough/Morfologia\n")
        f.write(f"Exactitud Validacion Cruzada 5-Fold: {np.mean(cv_scores) * 100:.2f}% (+/- {np.std(cv_scores) * 100:.2f}%)\n")
        f.write(f"Exactitud Conjunto de Prueba (20%): {test_acc * 100:.2f}%\n\n")
        f.write("VERIFICACION EN PATRONES CANONICOS:\n")
        for k, (pk, prob) in preset_checks.items():
            f.write(f"  - {k} -> pred={pk} ({prob}%)\n")
        f.write("\nMATRIZ DE CONFUSION:\n")
        f.write(str(confusion_matrix(y_test, y_pred, labels=classes)))
        f.write("\n\nREPORTE DE CLASIFICACION:\n")
        f.write(classification_report(y_test, y_pred, labels=classes))

    print(f"Entrenamiento completado. Exactitud Test: {test_acc * 100:.2f}% | CV: {np.mean(cv_scores) * 100:.2f}%", flush=True)
    print("Patrones canonicos:", preset_checks, flush=True)
    return model_path, test_acc, preset_checks


if __name__ == "__main__":
    build_and_train_vision_model()
