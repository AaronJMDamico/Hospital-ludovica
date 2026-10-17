"""Controlador para editar pedidos."""
from flask import abort, flash, g, redirect, render_template, request, url_for, current_app

from app.controllers.requests import requests_bp
from app.forms.requests.choices import contexto_formulario
from app.forms.requests.update import PedidoUpdateForm
from app.services.api.requests import (
    ESTADO_CONFIRMADO,
    ErrorPedido,
    actualizar_pedido,
    obtener_pedido,
)
from app.utils.decorators import jefe_permission_required


@requests_bp.route("/<int:request_id>/editar", methods=["GET", "POST"])
@jefe_permission_required("pedido_update")
def editar(request_id):
    """Permite cambiar nominaciones mientras el pedido siga Confirmado."""
    sector = g.current_user.sector
    try:
        pedido = obtener_pedido(sector.id, request_id)
    except ErrorPedido:
        abort(404)
    if pedido.estado_pedido.nombre != ESTADO_CONFIRMADO:
        flash("Solo se pueden modificar pedidos en estado Confirmado.", "error")
        return redirect(url_for("requests.mostrar", request_id=request_id))

    # Pre-rellenar los renglones con las nominaciones actuales
    if request.method == "GET":
        form = PedidoUpdateForm(data={"items": [
            {"persona_id": d.persona_id, "tipo_comida": d.tipo_comida.nombre}
            for d in pedido.detalles
        ]})
    else:
        form = PedidoUpdateForm()

    if form.validate_on_submit():
        try:
            pedido = actualizar_pedido(
                g.current_user, sector.id, request_id, form.items_data()
            )
        except ErrorPedido as e:
            if e.codigo == 404:
                abort(404)
            flash(e.mensaje, "error")
            for detalle in (e.detalles or {}).values():
                flash(
                    detalle if isinstance(detalle, str) else ", ".join(map(str, detalle)),
                    "error",
                )
        except Exception:
            current_app.logger.exception("Error al actualizar pedidos")
            flash("No fue posible actualizar el pedido. Error interno.", "error")
        else:
            flash("El pedido se actualizó correctamente.", "success")
            return redirect(url_for("requests.mostrar", request_id=pedido.id))

    status = 400 if form.is_submitted() else 200
    return render_template("requests/form.html", form=form, pedido=pedido, **contexto_formulario(sector)), status