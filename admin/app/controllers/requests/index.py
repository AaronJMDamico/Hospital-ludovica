"""Interfaz web para que el Jefe de Servicio gestione sus pedidos."""
from flask import abort, g, render_template, request

from app.controllers.requests import requests_bp
from app.services.api.requests import pedidos_paginados, resumen_pedidos
from app.utils.api.validators.requests import validar_filtros_pedidos
from app.utils.decorators import jefe_permission_required


@requests_bp.get("/")
@jefe_permission_required("pedido_index")
def index():
    """Muestra los pedidos del sector del Jefe autenticado."""
    sector_id = g.current_user.sector_id
    filtros, errores = validar_filtros_pedidos(request.args)
    if errores:
        abort(400, description="Los filtros de pedidos no son válidos.")

    page = request.args.get("page", 1, type=int)
    pagina = pedidos_paginados(sector_id, filtros, page)
    filtros_url = {
        clave: valor
        for clave, valor in request.args.items()
        if clave in {"fecha_inicio", "fecha_fin", "tipo_comida", "tipo_menu", "estado"}
    }
    return render_template(
        "requests/index.html",
        pedidos=pagina.items,
        pagina=pagina,
        filtros=filtros,
        filtros_url=filtros_url,
        resumen=resumen_pedidos(sector_id, filtros),
    )
