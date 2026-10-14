from flask import Blueprint

settings_bp = Blueprint("settings", __name__, url_prefix="/configuracion")

from app.controllers.settings import index