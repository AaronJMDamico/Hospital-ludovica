"""Controlador para crear pedidos."""
from flask import flash, g, redirect, render_template, url_for, current_app

from app.controllers.requests import requests_bp
from app.forms.requests.choices import contexto_formulario
from app.forms.requests.create import PedidoForm
from app.services.api.requests import ErrorPedido, crear_pedidos
from app.utils.decorators import jefe_permission_required


@requests_bp.route("/nuevo", methods=["GET", "POST"])
@jefe_permission_required("pedido_new")
def nuevo():
    """Crea pedidos para el sector del Jefe de Servicio."""
    form = PedidoForm()
    sector = g.current_user.sector

    if form.validate_on_submit():
        try:
            pedidos = crear_pedidos(
                g.current_user,
                sector.id,
                form.fecha_inicio.data,
                form.fecha_fin.data,
                form.items_data(),
                form.periodicidad.data,
            )
        except ErrorPedido as e:
            flash(e.mensaje, "error")
            for detalle in (e.detalles or {}).values():
                flash(
                    detalle if isinstance(detalle, str) else ", ".join(map(str, detalle)),
                    "error",
                )
        except Exception:
            current_app.logger.exception("Error al crear pedidos")
            flash("No fue posible crear los pedidos. Error interno.", "error")
        else:
            flash(f"Se crearon {len(pedidos)} pedido(s) correctamente.", "success")
            return redirect(url_for("requests.mostrar", request_id=pedidos[0].id))

    status = 400 if form.is_submitted() else 200
    return (
        render_template(
            "requests/form.html",
            form=form,
            pedido=None,
            **contexto_formulario(sector),
        ),
        status,
    )