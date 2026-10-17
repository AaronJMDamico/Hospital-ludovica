"""Controller para consultar el detalle de un sector."""
from flask import abort, render_template

from app.controllers.sectors import sectors_bp
from app.database.models import Sector
from app.utils.decorators import admin_permission_required


@sectors_bp.get("/<int:sector_id>")
@admin_permission_required("sector_show")
def mostrar(sector_id):
    """Muestra el detalle de un sector y sus usuarios."""
    sector = Sector.find_by_id(sector_id)
    if sector is None:
        abort(404)
    return render_template(
        "sectors/show.html",
        sector=sector,
        tiene_asociados=sector.tiene_asociados(),
    )