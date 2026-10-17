"""Controlador para consultar el detalle de un pedido."""
from flask import abort, g, render_template

from app.controllers.requests import requests_bp
from app.services.api.requests import ErrorPedido, obtener_pedido
from app.utils.decorators import jefe_permission_required


@requests_bp.get("/<int:request_id>")
@jefe_permission_required("pedido_show")
def mostrar(request_id):
    """Consulta un pedido del sector del usuario autenticado."""
    try:
        pedido = obtener_pedido(g.current_user.sector_id, request_id)
    except ErrorPedido:
        abort(404)
    return render_template("requests/show.html", pedido=pedido)