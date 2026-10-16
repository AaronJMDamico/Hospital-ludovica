"""Interfaz web para que el Jefe de Servicio gestione sus pedidos."""

from flask import (
    abort,
    render_template,
    request,
)

from app.controllers.requests import requests_bp
from app.controllers.requests.create import _sector_jefe
from app.extensions import db
from app.services.api import requests as servicio
from app.utils.api.validators.requests import (
    validar_filtros_pedidos,
)

COMIDAS = ("Desayuno", "Almuerzo", "Merienda", "Cena")


@requests_bp.get("/")
def index():
    """Muestra los pedidos del sector del Jefe autenticado."""
    sector_id = _sector_jefe()
    filtros, errores = validar_filtros_pedidos(request.args)
    if errores:
        abort(400, description="Los filtros de pedidos no son válidos.")

    pagina = db.paginate(
        servicio.consulta_pedidos(sector_id, filtros),
        per_page=25,
        error_out=False,
    )
    filtros_url = {
        clave: valor
        for clave, valor in request.args.items()
        if clave in {"fecha_inicio", "fecha_fin", "tipo_comida", "estado"}
    }
    return render_template(
        "requests/index.html",
        pedidos=pagina.items,
        pagina=pagina,
        filtros=filtros,
        filtros_url=filtros_url,
        resumen=servicio.resumen_pedidos(sector_id, filtros),
    )