from flask import abort, render_template

from app.controllers.requests import requests_bp
from app.controllers.requests.create import _sector_jefe
from app.services.api import requests as servicio
from app.services.api.requests import ErrorPedido


@requests_bp.get("/<int:request_id>")
def mostrar(request_id):
    """Consulta un pedido del sector del usuario autenticado."""
    sector_id = _sector_jefe()
    try:
        pedido = servicio.obtener_pedido(sector_id, request_id)
    except ErrorPedido:
        abort(404)
    return render_template("requests/show.html", pedido=pedido)
