"""Controlador para eliminar pedidos."""
from flask import abort, flash, g, redirect, url_for, current_app

from app.controllers.requests import requests_bp
from app.services.api.requests import ErrorPedido, eliminar_pedido
from app.utils.decorators import jefe_permission_required


@requests_bp.post("/<int:request_id>/eliminar")
@jefe_permission_required("pedido_destroy")
def eliminar(request_id):
    """Elimina el pedido solamente si todavía está Confirmado."""
    try:
        eliminar_pedido(g.current_user, g.current_user.sector_id, request_id)
    except ErrorPedido as e:
        if e.codigo == 404:
            abort(404)
        flash(e.mensaje, "error")
        return redirect(url_for("requests.mostrar", request_id=request_id))
    except Exception:
        current_app.logger.exception("Error al eliminar pedidos")
        flash("No fue posible eliminar el pedido. Error interno.", "error")
        return redirect(url_for("requests.mostrar", request_id=request_id))
    flash("El pedido se eliminó correctamente.", "success")
    return redirect(url_for("requests.index"))
