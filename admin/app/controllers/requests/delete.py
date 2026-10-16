from flask import g, abort, flash, redirect, url_for

from app.controllers.requests import requests_bp
from app.controllers.requests.create import _sector_jefe
from app.services.api import requests as servicio
from app.services.api.requests import ErrorPedido


@requests_bp.post("/<int:request_id>/eliminar")
def eliminar(request_id):
    """Elimina el pedido solamente si todavía está Confirmado."""
    sector_id = _sector_jefe()
    try:
        servicio.eliminar_pedido(g.current_user, sector_id, request_id)
    except ErrorPedido as error:
        if error.codigo == 404:
            abort(404)
        flash(error.mensaje, "error")
        return redirect(url_for("requests.mostrar", request_id=request_id))
    flash("El pedido se eliminó correctamente.", "success")
    return redirect(url_for("requests.index"))
