from flask import render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from app.blueprints.admission import admission_bp
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.vital_measurement import VitalMeasurement, VitalSourceConstants, ConsciousnessConstants
from app.models.red_flag import RedFlag, CaseRedFlag
from app.models.user import RoleConstants
from app.services.auth_service import role_required
from app.services.admission_service import (
    register_patient,
    create_case_for_patient,
    record_vitals,
    assign_case_red_flags
)
from app.extensions import db

@admission_bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.ADMIN)
def new_admission():
    if request.method == "POST":
        data = request.get_json() if request.is_json else request.form

        is_anonymous = str(data.get("is_anonymous", "")).lower() in ["true", "1", "on"]
        try:
            age = int(data.get("age", 0))
            gender = data.get("gender", "Masculino")
            national_id = data.get("national_id")
            first_name = data.get("first_name")
            last_name = data.get("last_name")
            soaps_code = data.get("soaps_code")
            sus_code = data.get("sus_code")
            otb_origin = data.get("otb_origin")
            consultation_reason = data.get("consultation_reason")
            consultation_detail = (data.get("consultation_reason_detail") or "").strip()
            if consultation_detail:
                consultation_reason = f"{consultation_reason} — {consultation_detail}" if consultation_reason else consultation_detail

            patient = register_patient(
                age=age,
                gender=gender,
                national_id=national_id,
                first_name=first_name,
                last_name=last_name,
                is_anonymous=is_anonymous,
                soaps_code=soaps_code,
                sus_code=sus_code,
                otb_origin=otb_origin,
                consultation_reason=consultation_reason
            )
            case = create_case_for_patient(patient.id)

            photo_base64 = (data.get("photo_base64") or "").strip()
            if photo_base64:
                from app.services.lesion_vision_engine import decode_base64_image, analyze_lesion_image
                from app.services.specialty_routing_service import auto_classify_and_dispatch_case
                bgr_img = decode_base64_image(photo_base64)
                analysis = analyze_lesion_image(bgr_img, mode_hint="auto")
                if analysis.get("consultation_reason_es"):
                    patient.consultation_reason = analysis["consultation_reason_es"]
                    db.session.commit()
                auto_res = auto_classify_and_dispatch_case(
                    case_id=case.id,
                    user_id=current_user.id,
                    lesion_code=analysis.get("lesion_code"),
                    trigger_source="admission_photo_direct",
                    finding_title=analysis.get("title_es"),
                    notify_doctor=True
                )
                routing = auto_res["routing"]
                if request.is_json:
                    return jsonify({
                        "status": "success",
                        "message": "Caso registrado, triaje asignado y especialista alertado.",
                        "patient": patient.to_dict(),
                        "case": case.to_dict(),
                        "vision_analysis": analysis,
                        "auto_triage": auto_res
                    }), 201

                flash(
                    f"Caso {case.case_number} admitido · Detectado por foto: {analysis['title_es']} ({analysis['confidence_percent']}%) · "
                    f"Asignado directo a {auto_res['triage_label_es']} · "
                    f"Alerta enviada a {routing['doctor_name']} ({routing['specialty']} — {routing['area_name']}).",
                    "success"
                )
                return redirect(url_for("admission.case_detail", case_id=case.id))

            from app.services.specialty_routing_service import determine_specialty_and_area
            spec, _, area_code, area_name = determine_specialty_and_area(case, level=3)
            case.assigned_specialty = spec
            case.destination_area_code = area_code
            case.destination_area_name = area_name
            db.session.commit()

            if request.is_json:
                return jsonify({
                    "status": "success",
                    "message": "Caso registrado exitosamente.",
                    "patient": patient.to_dict(),
                    "case": case.to_dict()
                }), 201

            flash(f"Caso {case.case_number} abierto para {patient.get_full_name()}.", "success")
            return redirect(url_for("admission.case_detail", case_id=case.id))

        except ValueError as e:
            if request.is_json:
                return jsonify({"status": "error", "message": str(e)}), 400
            flash(str(e), "danger")

    return render_template("admission/new_patient.html")

@admission_bp.route("/cases", methods=["GET"])
@login_required
def list_cases():
    status = request.args.get("status")
    query = EmergencyCase.query
    if status:
        query = query.filter_by(status=status)
    cases = query.order_by(EmergencyCase.arrived_at.desc()).all()

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({
            "status": "success",
            "cases": [c.to_dict() for c in cases]
        }), 200

    return render_template("admission/case_list.html", cases=cases)

@admission_bp.route("/case/<int:case_id>", methods=["GET"])
@login_required
def case_detail(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        if request.is_json or request.headers.get("Accept") == "application/json":
            return jsonify({"status": "error", "message": "Caso no encontrado."}), 404
        flash("Caso no encontrado.", "danger")
        return redirect(url_for("admission.list_cases"))

    latest_vitals = case.vitals.order_by(VitalMeasurement.measured_at.desc()).first()
    vitals_history = case.vitals.order_by(VitalMeasurement.measured_at.asc()).all()
    vitals_history_data = [v.to_dict() for v in vitals_history]
    red_flags = RedFlag.query.filter_by(is_active=True).all()
    assigned_flags = [crf.red_flag_id for crf in case.case_red_flags.all()]

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({
            "status": "success",
            "case": case.to_dict(),
            "latest_vitals": latest_vitals.to_dict() if latest_vitals else None,
            "assigned_red_flags": [crf.to_dict() for crf in case.case_red_flags.all()]
        }), 200

    return render_template(
        "admission/case_detail.html",
        case=case,
        latest_vitals=latest_vitals,
        vitals_history=vitals_history,
        vitals_history_data=vitals_history_data,
        red_flags=red_flags,
        assigned_flags=assigned_flags,
        consciousness_options=ConsciousnessConstants.ALL_STATES,
        consciousness_labels=ConsciousnessConstants.LABELS_ES
    )

@admission_bp.route("/case/<int:case_id>/vitals", methods=["POST"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.DOCTOR, RoleConstants.ADMIN)
def add_vitals(case_id):
    data = request.get_json() if request.is_json else request.form
    try:
        source = data.get("source", VitalSourceConstants.MANUAL)
        heart_rate = data.get("heart_rate")
        respiratory_rate = data.get("respiratory_rate")
        spo2 = data.get("spo2")
        systolic_bp = data.get("systolic_bp")
        diastolic_bp = data.get("diastolic_bp")
        temperature = data.get("temperature")
        consciousness = data.get("consciousness", ConsciousnessConstants.ALERT)
        on_oxygen = str(data.get("on_oxygen", "")).lower() in ["true", "1", "on"]
        signal_quality = data.get("signal_quality")

        measurement = record_vitals(
            case_id=case_id,
            source=source,
            heart_rate=heart_rate,
            respiratory_rate=respiratory_rate,
            spo2=spo2,
            systolic_bp=systolic_bp,
            diastolic_bp=diastolic_bp,
            temperature=temperature,
            consciousness=consciousness,
            on_oxygen=on_oxygen,
            signal_quality=signal_quality
        )

        from app.services.specialty_routing_service import auto_classify_and_dispatch_case
        auto_res = auto_classify_and_dispatch_case(
            case_id=case_id,
            user_id=current_user.id,
            trigger_source="manual_vitals"
        )
        routing = auto_res["routing"]

        if request.is_json:
            return jsonify({
                "status": "success",
                "message": "Signos vitales registrados y caso clasificado automaticamente.",
                "measurement": measurement.to_dict(),
                "auto_triage": auto_res
            }), 201

        flash(
            f"Signos guardados · Clasificado automáticamente en {auto_res['triage_label_es']} · "
            f"Derivado a {routing['specialty']} ({routing['doctor_name']}) — Área: {routing['area_name']}.",
            "success"
        )
        return redirect(url_for("admission.case_detail", case_id=case_id))

    except ValueError as e:
        if request.is_json:
            return jsonify({"status": "error", "message": str(e)}), 400
        flash(str(e), "danger")
        return redirect(url_for("admission.case_detail", case_id=case_id))

@admission_bp.route("/case/<int:case_id>/red-flags", methods=["POST"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.DOCTOR, RoleConstants.ADMIN)
def update_case_red_flags(case_id):
    if request.is_json:
        data = request.get_json() or {}
        flag_ids = data.get("red_flag_ids", [])
    else:
        flag_ids = request.form.getlist("red_flags")

    try:
        assigned = assign_case_red_flags(case_id, flag_ids)
        from app.services.specialty_routing_service import auto_classify_and_dispatch_case
        auto_res = auto_classify_and_dispatch_case(
            case_id=case_id,
            user_id=current_user.id,
            trigger_source="red_flags"
        )
        routing = auto_res["routing"]
        if request.is_json:
            return jsonify({
                "status": "success",
                "message": "Banderas rojas actualizadas y triaje reclasificado automaticamente.",
                "assigned": assigned,
                "auto_triage": auto_res
            }), 200

        flash(
            f"Banderas rojas actualizadas · Nivel {auto_res['final_level']} · "
            f"Derivado a {routing['specialty']} ({routing['area_code']}).",
            "success"
        )
        return redirect(url_for("admission.case_detail", case_id=case_id))

    except ValueError as e:
        if request.is_json:
            return jsonify({"status": "error", "message": str(e)}), 400
        flash(str(e), "danger")
        return redirect(url_for("admission.case_detail", case_id=case_id))

@admission_bp.route("/red-flags", methods=["GET"])
@login_required
def list_red_flags():
    flags = RedFlag.query.filter_by(is_active=True).all()
    return jsonify({
        "status": "success",
        "red_flags": [f.to_dict() for f in flags]
    }), 200
