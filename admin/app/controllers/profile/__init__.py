from flask import Blueprint

profile_bp = Blueprint("profile", __name__, url_prefix="/perfil")

from app.controllers.profile import show