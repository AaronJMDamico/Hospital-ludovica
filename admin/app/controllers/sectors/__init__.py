from flask import Blueprint

sectors_bp = Blueprint("sectors", __name__, url_prefix="/sectores")

from app.controllers.sectors import create
from app.controllers.sectors import delete
from app.controllers.sectors import index
from app.controllers.sectors import show
from app.controllers.sectors import update
