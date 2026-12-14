from flask import Blueprint

rppg_bp = Blueprint("rppg", __name__, url_prefix="/rppg")

from app.blueprints.rppg import routes

