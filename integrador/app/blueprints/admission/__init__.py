from flask import Blueprint

admission_bp = Blueprint("admission", __name__, url_prefix="/admission")

from app.blueprints.admission import routes

