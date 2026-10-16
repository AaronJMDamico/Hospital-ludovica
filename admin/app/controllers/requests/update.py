from flask import abort, flash, redirect, url_for, request, g

from app.controllers.requests import requests_bp
from app.controllers.requests.create import _sector_jefe, _render_formulario, _items_formulario
from app.services.api import requests as servicio
from app.services.api.requests import ErrorPedido
from app.utils.api.validators.requests import validar_actualizacion_pedido


@requests_bp.route("/<int:request_id>/editar", methods=["GET", "POST"])
def editar(request_id):
    """Permite cambiar nominaciones mientras el pedido siga Confirmado."""
    sector_id = _sector_jefe()
    try:
        pedido = servicio.obtener_pedido(sector_id, request_id)
    except ErrorPedido:
        abort(404)
    if pedido.estado_pedido.nombre != servicio.ESTADO_CONFIRMADO:
        flash("Solo se pueden modificar pedidos en estado Confirmado.", "error")
        return redirect(url_for("requests.mostrar", request_id=request_id))

    if request.method == "POST":
        items, errores_items = _items_formulario(request.form)
        datos, errores = validar_actualizacion_pedido({"items": items})
        errores.update(errores_items)
        if errores:
            return _render_formulario(
                sector_id,
                pedido=pedido,
                fecha_inicio=pedido.fecha.isoformat(),
                fecha_fin=pedido.fecha.isoformat(),
                items=items,
                errores=errores,
                status=400,
            )
        try:
            pedido = servicio.actualizar_pedido(
                g.current_user, sector_id, request_id, datos["items"]
            )
        except ErrorPedido as error:
            flash(error.mensaje, "error")
            return redirect(url_for("requests.mostrar", request_id=request_id))
        flash("El pedido se actualizó correctamente.", "success")
        return redirect(url_for("requests.mostrar", request_id=pedido.id))

    items = [
        {
            "persona_id": str(detalle.persona_id),
            "tipo_comida": detalle.tipo_comida.nombre,
        }
        for detalle in pedido.detalles
    ]
    return _render_formulario(
        sector_id,
        pedido=pedido,
        fecha_inicio=pedido.fecha.isoformat(),
        fecha_fin=pedido.fecha.isoformat(),
        items=items,
    )
