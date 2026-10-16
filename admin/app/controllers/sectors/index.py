"""Controlador de listado de sectores."""
from flask import abort, render_template, request

from app.controllers.sectors import sectors_bp
from app.database.models import Sector, User
from app.services.settings.site import get_items_per_page
from app.utils.decorators import admin_permission_required

ROL_JEFE = "Jefe de Servicio"


@sectors_bp.get("/")
@admin_permission_required("sector_index")
def index():
    """Lista los sectores aplicando los filtros recibidos por query string."""
    nombre = request.args.get("nombre", "").strip()
    estado = request.args.get("estado", "")
    jefe = request.args.get("jefe", "")
    ordenar = request.args.get("ordenar", "nombre")
    sentido = request.args.get("sentido", "asc")

    if estado not in ("", "activo", "inactivo"):
        abort(400, description="El filtro de estado no es válido.")
    if ordenar not in ("nombre", "fecha_creacion"):
        abort(400, description="El criterio de orden no es válido.")
    if sentido not in ("asc", "desc"):
        abort(400, description="El sentido del orden no es válido.")
    if jefe and not jefe.isdecimal():
        abort(400, description="El filtro de Jefe de Servicio no es válido.")

    filters = {
        "nombre": nombre,
        "estado": estado,
        "jefe_id": int(jefe) if jefe else None,
        "jefe_rol": ROL_JEFE,
    }
    page = request.args.get("page", 1, type=int)
    pagina = Sector.search(filters, ordenar, sentido, page, get_items_per_page())

    return render_template(
        "sectors/index.html",
        sectores=pagina.items,
        pagina=pagina,
        nombre_filtro=nombre,
        estado_filtro=estado,
        jefe_filtro=jefe,
        ordenar=ordenar,
        sentido=sentido,
        jefes=User.find_with_sector_by_role(ROL_JEFE),
    )