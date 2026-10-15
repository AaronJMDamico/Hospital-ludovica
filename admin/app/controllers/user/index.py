from flask import render_template, request

from app.controllers.user import user_bp
from app.database.models.role import Role
from app.database.models.sector import Sector
from app.database.models.user import User
from app.extensions import db
from app.services.settings.site import get_items_per_page
from app.utils.decorators import admin_permission_required

FILTER_KEYS = ("email", "nombre", "dni", "activo", "rol_id", "sector_id")
SORTABLE = ("apellido", "email", "dni", "activo", "fecha_creacion")
MAX_USUARIOS_POR_PAGINA = 25


def _parse_filters(args):
    """Convierte los parámetros de la URL en filtros tipados y saneados."""
    return {
        "email": args.get("email", "").strip(),
        "nombre": args.get("nombre", "").strip(),
        "dni": args.get("dni", "").strip(),
        "activo": {"1": True, "0": False}.get(args.get("activo", "")),
        "rol_id": args.get("rol_id", type=int),
        "sector_id": args.get("sector_id", type=int),
    }


@user_bp.get("/")
@admin_permission_required("usuario_index")
def index():
    """Lista los usuarios aplicando los filtros recibidos por query string."""
    filters = _parse_filters(request.args)

    sort = request.args.get("sort", "apellido")
    if sort not in SORTABLE:
        sort = "apellido"
    direction = "desc" if request.args.get("direction") == "desc" else "asc"
    page = request.args.get("page", 1, type=int)

    per_page = min(get_items_per_page(), MAX_USUARIOS_POR_PAGINA)
    pagination = User.search(filters, sort, direction, page, per_page)

    # Parámetros que deben conservarse en los links de orden y paginación
    query_args = {k: request.args[k] for k in FILTER_KEYS if request.args.get(k)}
    if sort != "apellido" or direction != "asc":
        query_args.update(sort=sort, direction=direction)

    sectors = db.session.scalars(db.select(Sector).order_by(Sector.nombre)).all()

    return render_template(
        "users/index.html",
        pagination=pagination,
        users=pagination.items,
        filters=request.args,
        query_args=query_args,
        sort=sort,
        direction=direction,
        roles=Role.all(),
        sectors=sectors,
    )