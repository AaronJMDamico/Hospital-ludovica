from flask import Blueprint

user_bp = Blueprint("users", __name__, url_prefix="/usuarios")

from app.controllers.user import block
from app.controllers.user import index
from app.controllers.user import create
from app.controllers.user import update
from app.controllers.user import delete
from app.controllers.user import show