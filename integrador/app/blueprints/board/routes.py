from datetime import datetime, timezone
from flask import render_template, jsonify, request
from flask_login import login_required, current_user
from app.blueprints.board import board_bp
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.alert import Alert
from app.services.triage_engine import get_target_time_minutes
from app.services.alert_service import get_active_alerts, acknowledge_alert

LEVEL_LABELS_SHORT = {
    1: "NIVEL 1 - RESUCITACION",
    2: "NIVEL 2 - EMERGENCIA",
    3: "NIVEL 3 - URGENCIA",
    4: "NIVEL 4 - MENOR",
    5: "NIVEL 5 - NO URGENTE"
}

def get_prioritized_queue():
    active_statuses = [
        CaseStatusConstants.WAITING_TRIAGE,
        CaseStatusConstants.TRIAGED,
        CaseStatusConstants.IN_CARE,
        CaseStatusConstants.OBSERVATION
    ]

    cases = EmergencyCase.query.filter(EmergencyCase.status.in_(active_statuses)).all()
    now_utc = datetime.now(timezone.utc)

    case_items = []
    for c in cases:
        level = c.current_level or 99
        elapsed_seconds = (now_utc - c.arrived_at.replace(tzinfo=timezone.utc)).total_seconds() if c.arrived_at else 0
        elapsed_minutes = int(elapsed_seconds // 60)

        target_minutes = get_target_time_minutes(level) if c.current_level else 15
        is_wait_exceeded = (elapsed_minutes > target_minutes) and (c.status in [CaseStatusConstants.WAITING_TRIAGE, CaseStatusConstants.TRIAGED])

        case_items.append({
            "id": c.id,
            "case_number": c.case_number,
            "patient_name": c.patient.get_full_name() if c.patient else "NN",
            "patient_age": c.patient.age if c.patient else 0,
            "patient_gender": c.patient.gender if c.patient else "-",
            "status": c.status,
            "status_label_es": c.to_dict()["status_label_es"],
            "current_level": c.current_level,
            "level_label_es": LEVEL_LABELS_SHORT.get(c.current_level, "EN ESPERA DE TRIAJE"),
            "assigned_specialty": c.assigned_specialty or "Triaje / Evaluacion General",
            "assigned_doctor_name": c.assigned_doctor_name or "Por asignar",
            "destination_area_code": c.destination_area_code or "--",
            "destination_area_name": c.destination_area_name or "Sala de Espera Urgencias",
            "arrived_at": c.arrived_at.isoformat() if c.arrived_at else None,
            "arrived_time_str": c.arrived_at.strftime("%H:%M:%S") if c.arrived_at else "--",
            "elapsed_minutes": elapsed_minutes,
            "target_minutes": target_minutes,
            "is_wait_exceeded": is_wait_exceeded,
            "is_synthetic": c.is_synthetic
        })

    case_items.sort(key=lambda x: (
        x["current_level"] if x["current_level"] is not None else 99,
        -1 if x["is_wait_exceeded"] else 0,
        x["arrived_at"] or ""
    ))

    return case_items

@board_bp.route("/", methods=["GET"])
@login_required
def index():
    queue = get_prioritized_queue()
    alerts = get_active_alerts()
    return render_template("board/emergency_board.html", initial_queue=queue, alerts=alerts)

@board_bp.route("/api/queue", methods=["GET"])
@login_required
def api_queue():
    queue = get_prioritized_queue()
    return jsonify({
        "status": "success",
        "count": len(queue),
        "queue": queue
    }), 200

@board_bp.route("/api/alerts", methods=["GET"])
@login_required
def api_alerts():
    alerts = get_active_alerts()
    return jsonify({
        "status": "success",
        "alerts": [a.to_dict() for a in alerts]
    }), 200

@board_bp.route("/api/acknowledge-alert/<int:alert_id>", methods=["POST"])
@login_required
def api_ack_alert(alert_id):
    try:
        ack = acknowledge_alert(alert_id, current_user.id)
        return jsonify({
            "status": "success",
            "message": "Alerta reconocida.",
            "alert": ack.to_dict()
        }), 200
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 404

