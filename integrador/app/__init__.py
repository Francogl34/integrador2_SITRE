import os
from flask import Flask, jsonify, render_template, redirect, url_for
from flask_login import current_user
from app.config import config_by_name
from app.extensions import db, migrate, login_manager, socketio
from app.models.user import User

def create_app(config_name=None):
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "development")

    app = Flask(__name__)
    app.config.from_object(config_by_name.get(config_name, config_by_name["default"]))

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    socketio.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from app.blueprints.auth import auth_bp
    from app.blueprints.admission import admission_bp
    from app.blueprints.triage import triage_bp
    from app.blueprints.board import board_bp
    from app.blueprints.rppg import rppg_bp
    from app.blueprints.doctor import doctor_bp
    from app.blueprints.resources import resources_bp
    from app.blueprints.analytics import analytics_bp
    from app.blueprints.admin import admin_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(admission_bp)
    app.register_blueprint(triage_bp)
    app.register_blueprint(board_bp)
    app.register_blueprint(rppg_bp)
    app.register_blueprint(doctor_bp)
    app.register_blueprint(resources_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(admin_bp)

    from app.sockets import events
    from app.blueprints.auth.routes import get_home_endpoint_for_role

    @app.context_processor
    def inject_global_labels():
        role_labels = {
            "nurse": "Enfermeria de Triaje",
            "doctor": "Medico de Emergencia",
            "area_manager": "Responsable de Recursos",
            "director": "Direccion del Centro",
            "admin": "Administrador del Sistema"
        }
        return {
            "ROLE_LABELS": role_labels,
            "SYSTEM_PROTOTYPE_NOTICE": "PROTOTIPO ACADEMICO - DATOS SINTETICOS",
            "APP_NAME": "SITRE | CSI Sarcobamba",
            "APP_FULL_NAME": "Sistema Inteligente de Triaje y Recursos - Centro de Salud Integral Sarcobamba",
            "HEALTH_CENTER_NAME": "Centro de Salud Integral Sarcobamba",
            "HEALTH_NETWORK": "Red de Salud 1 - Cercado (Cochabamba)",
            "CARE_LEVEL": "Primer Nivel de Atencion Integral (Ley 1152 SUS)"
        }

    @app.errorhandler(403)
    def forbidden_error(error):
        if app.testing:
            return jsonify({
                "error": "Acceso denegado",
                "message": "No tiene autorizacion para este recurso."
            }), 403
        return render_template("base.html", error_message="Acceso denegado. No posee los permisos requeridos."), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return jsonify({
            "error": "No encontrado",
            "message": "El recurso solicitado no existe."
        }), 404

    @app.route("/portal")
    def portal():
        portal_stats = {
            "total_cases": 0,
            "active_cases": 0,
            "active_alerts": 0,
            "level_counts": {1: 0, 2: 0, 3: 0, 4: 0, 5: 0},
            "area_occupancy": [],
            "top_reasons": {
                "Trauma / Heridas / Fracturas": 0,
                "Infecciones Respiratorias (IRA)": 0,
                "Infecciones / Quemaduras / Piel": 0,
                "Gastrointestinal / Dolor Agudo": 0,
                "Cardiovascular / Hipertension": 0,
                "Otros Motivos": 0
            }
        }
        try:
            from app.models.emergency_case import EmergencyCase, CaseStatusConstants
            from app.models.patient import Patient
            from app.models.alert import Alert
            from app.services.resource_service import get_capacity_summary

            active_statuses = {
                CaseStatusConstants.WAITING_TRIAGE,
                CaseStatusConstants.TRIAGED,
                CaseStatusConstants.IN_CARE,
                CaseStatusConstants.OBSERVATION,
            }
            cases = EmergencyCase.query.all()
            portal_stats["total_cases"] = len(cases)
            portal_stats["active_cases"] = sum(1 for c in cases if c.status in active_statuses)
            portal_stats["active_alerts"] = Alert.query.filter_by(is_resolved=False).count()

            for c in cases:
                if c.current_level in portal_stats["level_counts"]:
                    portal_stats["level_counts"][c.current_level] += 1

            cap = get_capacity_summary()
            portal_stats["area_occupancy"] = [
                {
                    "label": data["label_es"],
                    "occupied": data["occupied"],
                    "free": data["free"],
                    "total": data["total"],
                    "occupancy_percent": data["occupancy_percent"],
                    "is_saturated": data["is_saturated"],
                }
                for data in cap.get("areas", {}).values()
            ]

            reasons_map = portal_stats["top_reasons"]
            for (reason_text,) in db.session.query(Patient.consultation_reason).all():
                txt = (reason_text or "").lower()
                if any(k in txt for k in ("fractura", "luxacion", "corte", "herida", "trauma", "esguince", "hematoma", "contusion", "mordedura")):
                    reasons_map["Trauma / Heridas / Fracturas"] += 1
                elif any(k in txt for k in ("respirat", "ira", "disnea", "bronco", "neumon", "faringo", "oxigen")):
                    reasons_map["Infecciones Respiratorias (IRA)"] += 1
                elif any(k in txt for k in ("quemadura", "pus", "infect", "celulitis", "irritacion", "dermatit", "inflamacion", "edema")):
                    reasons_map["Infecciones / Quemaduras / Piel"] += 1
                elif any(k in txt for k in ("gastro", "abdominal", "deshidrat", "diarrea")):
                    reasons_map["Gastrointestinal / Dolor Agudo"] += 1
                elif any(k in txt for k in ("hipertens", "toracico", "cardio", "presion", "shock", "convuls")):
                    reasons_map["Cardiovascular / Hipertension"] += 1
                else:
                    reasons_map["Otros Motivos"] += 1
        except Exception:
            pass

        return render_template("portal.html", portal_stats=portal_stats)

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for(get_home_endpoint_for_role(current_user.role)))
        return redirect(url_for("portal"))

    return app
