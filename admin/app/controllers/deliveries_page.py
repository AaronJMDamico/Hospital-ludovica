
"""Página web del resumen de entregas diarias."""

from datetime import date

from flask import Blueprint, abort, g, render_template

from app.database.models.catalogues import FoodType
from app.database.models.sector import Sector
from app.extensions import db
from app.services.api.api_token import emitir_token
from app.utils.decorators import permission_required


bp = Blueprint("deliveries_page", __name__)

ROLES_ENTREGAS_DIARIAS = {
    "Administrador",
    "Servicio de Alimentacion",
    "Sector Comedor",
}


@bp.get("/entregas-diarias")
@permission_required("resumen_index")
def index():
    """Muestra el resumen solo a los roles habilitados."""

    usuario = g.current_user

    if usuario.rol.nombre not in ROLES_ENTREGAS_DIARIAS:
        abort(403)

    # La API usa tokens Bearer, independientes de la sesión web.
    api_token, _registro = emitir_token(usuario)

    sectores = Sector.all_active()
    tipos_comida = db.session.scalars(
        db.select(FoodType).order_by(FoodType.nombre)
    ).all()

    return render_template(
        "deliveries/daily_summary.html",
        api_token=api_token,
        sectores=sectores,
        tipos_comida=tipos_comida,
        fecha_hoy=date.today().isoformat(),
    )
