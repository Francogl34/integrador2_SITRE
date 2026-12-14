from flask import render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from app.blueprints.triage import triage_bp
from app.models.emergency_case import EmergencyCase
from app.models.vital_measurement import VitalMeasurement
from app.models.user import RoleConstants
from app.services.auth_service import role_required
from app.services.triage_engine import compute_triage_suggestion, confirm_triage_assessment
from app.extensions import db
import os

LEVEL_LABELS_ES = {
    1: "Nivel 1 - Resucitacion (Atencion Inmediata)",
    2: "Nivel 2 - Emergencia (Muy Urgente)",
    3: "Nivel 3 - Urgencia",
    4: "Nivel 4 - Urgencia Menor",
    5: "Nivel 5 - No Urgente"
}

@triage_bp.route("/case/<int:case_id>/evaluate", methods=["GET", "POST"])
@login_required
@role_required(RoleConstants.NURSE, RoleConstants.DOCTOR, RoleConstants.ADMIN)
def evaluate_case(case_id):
    case = db.session.get(EmergencyCase, case_id)
    if not case:
        if request.is_json or request.headers.get("Accept") == "application/json":
            return jsonify({"status": "error", "message": "Caso no encontrado."}), 404
        flash("Caso no encontrado.", "danger")
        return redirect(url_for("admission.list_cases"))

    if request.method == "POST":
        data = request.get_json() if request.is_json else request.form
        final_level = data.get("final_level")
        override_reason = data.get("override_reason")

        try:
            assessment = confirm_triage_assessment(
                case_id=case.id,
                final_level=final_level,
                user_id=current_user.id,
                override_reason=override_reason
            )

            if request.is_json:
                return jsonify({
                    "status": "success",
                    "message": "Evaluacion de triaje confirmada.",
                    "assessment": assessment.to_dict()
                }), 200

            flash(f"Triaje confirmado como {LEVEL_LABELS_ES.get(assessment.final_level)}.", "success")
            return redirect(url_for("admission.case_detail", case_id=case.id))

        except ValueError as e:
            if request.is_json:
                return jsonify({"status": "error", "message": str(e)}), 400
            flash(str(e), "danger")

    suggestion = compute_triage_suggestion(case.id)
    latest_vitals = case.vitals.order_by(VitalMeasurement.measured_at.desc()).first()

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({
            "status": "success",
            "suggestion": suggestion,
            "case": case.to_dict(),
            "latest_vitals": latest_vitals.to_dict() if latest_vitals else None
        }), 200

    return render_template(
        "triage/evaluate.html",
        case=case,
        latest_vitals=latest_vitals,
        suggestion=suggestion,
        level_labels=LEVEL_LABELS_ES
    )

@triage_bp.route("/metrics", methods=["GET"])
@login_required
def triage_metrics():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    report_path = os.path.join(base_dir, "data", "models", "model_metrics_report.txt")
    content = "Reporte no disponible."
    if os.path.exists(report_path):
        with open(report_path, "r", encoding="utf-8") as f:
            content = f.read()

    return jsonify({
        "status": "success",
        "report": content
    }), 200

