from flask import Blueprint


staff_bp = Blueprint("staff", __name__, url_prefix="/admin/personal")
_PARAMS_FILTRO = ("dni", "q", "sector_id", "tipo_personal_id", "estado", "sort", "dir")

from app.controllers.staff import create
from app.controllers.staff import index
from app.controllers.staff import import_csv
from app.controllers.staff import download_csv_template
from app.controllers.staff import update
from app.controllers.staff import delete
