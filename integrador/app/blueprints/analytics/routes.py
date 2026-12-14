from flask import render_template, jsonify, request
from flask_login import login_required
from app.blueprints.analytics import analytics_bp
from app.models.emergency_case import EmergencyCase, CaseStatusConstants
from app.models.triage_assessment import TriageAssessment
from app.models.alert import Alert
from app.models.user import RoleConstants
from app.services.auth_service import role_required
from app.services.resource_service import get_capacity_summary

@analytics_bp.route("/dashboard", methods=["GET"])
@login_required
@role_required(RoleConstants.DIRECTOR, RoleConstants.ADMIN)
def director_dashboard():
    cases = EmergencyCase.query.all()
    total_cases = len(cases)

    door_to_triage_times = []
    triage_to_doctor_times = []

    level_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}

    for c in cases:
        if c.current_level and c.current_level in level_counts:
            level_counts[c.current_level] += 1

        if c.arrived_at and c.triaged_at:
            delta = (c.triaged_at - c.arrived_at).total_seconds() / 60.0
            if 0 <= delta <= 1440:
                door_to_triage_times.append(delta)

        if c.triaged_at and c.attended_at:
            delta_doc = (c.attended_at - c.triaged_at).total_seconds() / 60.0
            if 0 <= delta_doc <= 1440:
                triage_to_doctor_times.append(delta_doc)

    avg_door_to_triage = round(sum(door_to_triage_times) / len(door_to_triage_times), 1) if door_to_triage_times else 0.0
    avg_triage_to_doctor = round(sum(triage_to_doctor_times) / len(triage_to_doctor_times), 1) if triage_to_doctor_times else 0.0

    assessments = TriageAssessment.query.all()
    total_assessments = len(assessments)
    overridden_count = len([a for a in assessments if a.override_reason])
    override_rate = round((overridden_count / total_assessments * 100.0), 1) if total_assessments > 0 else 0.0

    capacity = get_capacity_summary()

    total_alerts = Alert.query.count()
    active_alerts = Alert.query.filter_by(is_resolved=False).count()

    metrics = {
        "total_cases": total_cases,
        "avg_door_to_triage_minutes": avg_door_to_triage,
        "avg_triage_to_doctor_minutes": avg_triage_to_doctor,
        "level_counts": level_counts,
        "total_assessments": total_assessments,
        "overridden_count": overridden_count,
        "override_rate_percent": override_rate,
        "total_alerts": total_alerts,
        "active_alerts": active_alerts,
        "capacity": capacity
    }

    if request.is_json or request.headers.get("Accept") == "application/json":
        return jsonify({"status": "success", "metrics": metrics}), 200

    return render_template("analytics/director_dashboard.html", metrics=metrics)

