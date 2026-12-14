import base64
import os
import tempfile
import cv2
from flask import render_template, request, jsonify, flash, redirect, url_for
from flask_login import login_required, current_user
from app.blueprints.rppg import rppg_bp
from app.models.emergency_case import EmergencyCase
from app.models.vital_measurement import VitalMeasurement, VitalSourceConstants, ConsciousnessConstants
from app.models.red_flag import RedFlag, CaseRedFlag
from app.models.user import RoleConstants
from app.services.auth_service import role_required
from app.services.rppg_engine import (
    process_video_frames,
    generate_simulated_rppg_frames
)
from app.services.lesion_vision_engine import (
    decode_base64_image,
    generate_synthetic_lesion_image,
    analyze_lesion_image
)
from app.services.admission_service import record_vitals
from app.services.audit_service import log_audit
from app.services.broadcast_service import broadcast_event
from app.extensions import db

@rppg_bp.route("/case/<int:case_id>/capture", methods=["GET"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.DOCTOR, RoleConstants.ADMIN)
def capture_modal(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        flash("Caso no encontrado.", "danger")
        return redirect(url_for("admission.list_cases"))

    return render_template("rppg/camera_modal.html", case=case)

@rppg_bp.route("/process-simulation/<int:case_id>", methods=["POST"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.DOCTOR, RoleConstants.ADMIN)
def process_simulation(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        return jsonify({"status": "error", "message": "Caso no encontrado."}), 404

    data = request.get_json() or {}
    target_hr = float(data.get("target_hr", 76.0))
    target_rr = float(data.get("target_rr", 16.0))
    low_quality = bool(data.get("simulate_low_quality", False))
    method = str(data.get("method", "pos")).lower()

    snr_sim = -25.0 if low_quality else 7.5

    frames = generate_simulated_rppg_frames(
        target_hr=target_hr,
        target_rr=target_rr,
        duration_seconds=10,
        fps=30,
        snr_db=snr_sim
    )

    result = process_video_frames(frames, fps=30.0, method=method)
    result["is_simulated"] = True
    return jsonify({
        "status": "success" if result["is_valid"] else "warning",
        "data": result
    }), 200

@rppg_bp.route("/process-video/<int:case_id>", methods=["POST"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.DOCTOR, RoleConstants.ADMIN)
def process_video_upload(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        return jsonify({"status": "error", "message": "Caso no encontrado."}), 404

    if "video" not in request.files:
        return jsonify({"status": "error", "message": "No se envio ningun archivo de video."}), 400

    file = request.files["video"]
    if file.filename == "":
        return jsonify({"status": "error", "message": "Archivo de video vacio."}), 400

    method = request.form.get("method", "pos").lower()

    temp_fd, temp_path = tempfile.mkstemp(suffix=".webm")
    try:
        os.close(temp_fd)
        file.save(temp_path)

        cap = cv2.VideoCapture(temp_path)
        frames = []
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not fps or fps < 10.0 or fps > 120.0:
            fps = 30.0

        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frames.append(frame)
        cap.release()

        if len(frames) == 0:
            return jsonify({"status": "error", "message": "No se pudieron decodificar fotogramas del video."}), 400

        result = process_video_frames(frames, fps=float(fps), method=method)
        return jsonify({
            "status": "success" if result["is_valid"] else "warning",
            "data": result
        }), 200

    except Exception as e:
        return jsonify({"status": "error", "message": f"Error al procesar video: {str(e)}"}), 500
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass

@rppg_bp.route("/apply/<int:case_id>", methods=["POST"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.DOCTOR, RoleConstants.ADMIN)
def apply_camera_vitals(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        return jsonify({"status": "error", "message": "Caso no encontrado."}), 404

    data = request.get_json() or {}
    heart_rate = data.get("heart_rate")
    respiratory_rate = data.get("respiratory_rate_experimental")
    snr = data.get("signal_quality_snr_db")
    spo2 = data.get("manual_spo2")
    systolic_bp = data.get("manual_systolic_bp")
    diastolic_bp = data.get("manual_diastolic_bp")
    temperature = data.get("manual_temperature", 36.5)
    consciousness = data.get("manual_consciousness", ConsciousnessConstants.ALERT)
    on_oxygen = bool(data.get("manual_on_oxygen", False))

    if heart_rate is None:
        return jsonify({"status": "error", "message": "Se requiere valor de frecuencia cardiaca estimado."}), 400

    measurement = record_vitals(
        case_id=case.id,
        source=VitalSourceConstants.CAMERA,
        heart_rate=heart_rate,
        respiratory_rate=respiratory_rate,
        spo2=spo2,
        systolic_bp=systolic_bp,
        diastolic_bp=diastolic_bp,
        temperature=temperature,
        consciousness=consciousness,
        on_oxygen=on_oxygen,
        signal_quality=snr
    )

    broadcast_event("vital_updated", {
        "case_id": case.id,
        "measurement": measurement.to_dict()
    })

    from app.services.specialty_routing_service import auto_classify_and_dispatch_case
    auto_res = auto_classify_and_dispatch_case(
        case_id=case.id,
        user_id=current_user.id,
        trigger_source="camera_rppg"
    )

    return jsonify({
        "status": "success",
        "message": "Signos por camara guardados y caso clasificado automaticamente.",
        "measurement": measurement.to_dict(),
        "auto_triage": auto_res
    }), 201


@rppg_bp.route("/analyze-lesion/<int:case_id>", methods=["POST"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.DOCTOR, RoleConstants.ADMIN)
def analyze_lesion(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        return jsonify({"status": "error", "message": "Caso no encontrado."}), 404

    data = request.get_json() or {}
    preset = data.get("preset")
    image_b64 = data.get("image_base64")
    mode_hint = str(data.get("mode_hint", "auto")).lower()
    auto_assign = bool(data.get("auto_assign", False))

    try:
        if preset:
            bgr_img = generate_synthetic_lesion_image(preset=preset)
            analysis = analyze_lesion_image(bgr_img, mode_hint="auto")
            _, buf = cv2.imencode(".png", bgr_img)
            preview_b64 = "data:image/png;base64," + base64.b64encode(buf).decode("utf-8")
            analysis["preview_image_base64"] = preview_b64
        else:
            bgr_img = decode_base64_image(image_b64)
            analysis = analyze_lesion_image(bgr_img, mode_hint=mode_hint)
            analysis["preview_image_base64"] = None

        if auto_assign:
            from app.services.specialty_routing_service import auto_classify_and_dispatch_case
            if case.patient and analysis.get("consultation_reason_es"):
                case.patient.consultation_reason = analysis["consultation_reason_es"]
                db.session.commit()

            auto_res = auto_classify_and_dispatch_case(
                case_id=case.id,
                user_id=current_user.id,
                lesion_code=analysis.get("lesion_code"),
                trigger_source="camera_photo_direct",
                finding_title=analysis.get("title_es"),
                notify_doctor=True
            )
            routing = auto_res["routing"]
            analysis["recommended_specialty"] = routing["specialty"]
            analysis["recommended_doctor_name"] = routing["doctor_name"]
            analysis["recommended_area_code"] = routing["area_code"]
            analysis["recommended_area_name"] = routing["area_name"]
            analysis["auto_assigned"] = True
            analysis["auto_triage"] = auto_res
        else:
            from app.services.specialty_routing_service import determine_specialty_and_area, _resolve_specialist_doctor
            spec, doc_uname, area_code, area_name = determine_specialty_and_area(
                case=case,
                level=analysis.get("suggested_triage_level"),
                lesion_code=analysis.get("lesion_code")
            )
            doc = _resolve_specialist_doctor(doc_uname, specialty=spec)
            analysis["recommended_specialty"] = spec
            analysis["recommended_doctor_name"] = doc.full_name if doc else "Medico de Guardia"
            analysis["recommended_area_code"] = area_code
            analysis["recommended_area_name"] = area_name
            analysis["auto_assigned"] = False

        return jsonify({
            "status": "success",
            "data": analysis
        }), 200
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": f"No se pudo analizar la imagen: {str(e)}"
        }), 400


@rppg_bp.route("/apply-lesion/<int:case_id>", methods=["POST"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.DOCTOR, RoleConstants.ADMIN)
def apply_lesion_finding(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        return jsonify({"status": "error", "message": "Caso no encontrado."}), 404

    data = request.get_json() or {}
    lesion_code = data.get("lesion_code", "corte_superficial")
    title_es = data.get("title_es", "Lesion Traumatica")
    depth_mm = data.get("estimated_depth_mm", 0.0)
    confidence = data.get("confidence_percent", 85.0)
    consultation_reason_es = data.get("consultation_reason_es")
    flag_massive_bleeding = bool(data.get("flag_massive_bleeding", False))

    old_reason = case.patient.consultation_reason if case.patient else None
    if case.patient and consultation_reason_es:
        case.patient.consultation_reason = consultation_reason_es

    if flag_massive_bleeding or lesion_code == "fractura_expuesta":
        rf = RedFlag.query.filter_by(code="MASSIVE_HEMORRHAGE").first()
        if rf:
            existing = CaseRedFlag.query.filter_by(case_id=case.id, red_flag_id=rf.id).first()
            if not existing:
                db.session.add(CaseRedFlag(case_id=case.id, red_flag_id=rf.id))

    db.session.commit()

    log_audit(
        action="ai_lesion_vision_applied",
        entity_name="emergency_case",
        entity_id=case.id,
        user_id=current_user.id,
        old_values={"consultation_reason": old_reason},
        new_values={
            "lesion_code": lesion_code,
            "title_es": title_es,
            "estimated_depth_mm": depth_mm,
            "confidence_percent": confidence,
            "consultation_reason": consultation_reason_es
        },
        reason=f"Deteccion visual IA aplicada: {title_es} (Confianza {confidence}%)"
    )

    from app.services.specialty_routing_service import auto_classify_and_dispatch_case
    auto_res = auto_classify_and_dispatch_case(
        case_id=case.id,
        user_id=current_user.id,
        lesion_code=lesion_code,
        trigger_source="camera_lesion_ai"
    )
    routing = auto_res["routing"]

    return jsonify({
        "status": "success",
        "message": (
            f"Hallazgo '{title_es}' aplicado · Clasificado en {auto_res['triage_label_es']} · "
            f"Derivado automáticamente a {routing['specialty']} ({routing['doctor_name']}) en {routing['area_name']}."
        ),
        "auto_triage": auto_res
    }), 200
