"""Controlador para consultar la ficha del sector del Jefe de Servicio."""
from flask import abort, g, render_template

from app.controllers.requests import requests_bp
from app.services.sectors.management import jefes_asignados
from app.utils.decorators import jefe_permission_required


@requests_bp.get("/sector")
@jefe_permission_required("pedido_index")
def mi_sector():
    """Consulta la ficha del sector asociado al Jefe autenticado."""
    sector = g.current_user.sector
    if sector is None:
        abort(404)
    return render_template(
        "requests/sector.html",
        sector=sector,
        jefes=jefes_asignados(sector),
    )