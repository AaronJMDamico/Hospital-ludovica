from flask import Blueprint

requests_bp = Blueprint("requests", __name__, url_prefix="/pedidos")


from app.controllers.requests import create
from app.controllers.requests import delete
from app.controllers.requests import index
from app.controllers.requests import show_request
from app.controllers.requests import show_sector
from app.controllers.requests import update