from datetime import date

from flask import request, g, abort, flash, redirect, url_for, render_template
from sqlalchemy.orm import selectinload

from app.controllers.requests import requests_bp
from app.controllers.requests.index import COMIDAS
from app.database.models import Quota
from app.extensions import db
from app.services.api import requests as servicio
from app.services.api.requests import ErrorPedido
from app.utils.api.validators.requests import validar_creacion_pedidos


@requests_bp.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    """Permite cargar pedidos diarios para una o varias fechas."""
    sector_id = _sector_jefe()
    if request.method == "POST":
        return _crear_pedido_desde_formulario(sector_id)
    hoy = date.today().isoformat()
    return _render_formulario(
        sector_id,
        fecha_inicio=hoy,
        fecha_fin=hoy,
    )


def _sector_jefe():
    if g.current_user.rol.nombre != "Jefe de Servicio":
        abort(403)
    if g.current_user.sector_id is None:
        abort(403)
    return g.current_user.sector_id


def _crear_pedido_desde_formulario(sector_id):
    items, errores_items = _items_formulario(request.form)
    cuerpo = {
        "periodicidad": request.form.get("periodicidad", "diaria"),
        "fecha_inicio": request.form.get("fecha_inicio", ""),
        "fecha_fin": request.form.get("fecha_fin", ""),
        "items": items,
    }
    datos, errores = validar_creacion_pedidos(cuerpo)
    errores.update(errores_items)
    if errores:
        return _render_formulario(
            sector_id,
            fecha_inicio=cuerpo["fecha_inicio"],
            fecha_fin=cuerpo["fecha_fin"],
            items=items,
            errores=errores,
            status=400,
        )
    try:
        pedidos = servicio.crear_pedidos(
            g.current_user,
            sector_id,
            datos["fecha_inicio"],
            datos["fecha_fin"],
            datos["items"],
        )
    except ErrorPedido as error:
        flash(error.mensaje, "error")
        if error.detalles:
            flash(
                " ".join(
                    str(mensaje) for mensaje in error.detalles.values()
                ),
                "error",
            )
        return _render_formulario(
            sector_id,
            fecha_inicio=cuerpo["fecha_inicio"],
            fecha_fin=cuerpo["fecha_fin"],
            items=items,
            status=error.codigo,
        )

    flash(
        f"Se crearon {len(pedidos)} pedido(s) correctamente.",
        "success",
    )
    return redirect(url_for("requests.mostrar", request_id=pedidos[0].id))


def _render_formulario(
    sector_id,
    *,
    pedido=None,
    fecha_inicio="",
    fecha_fin="",
    items=None,
    errores=None,
    status=200,
):
    personas = servicio.personal_disponible(sector_id)
    cupos = db.session.scalars(
        db.select(Quota)
        .where(Quota.sector_id == sector_id)
        .options(selectinload(Quota.tipo_comida))
        .order_by(Quota.tipo_comida_id)
    ).all()
    return (
        render_template(
            "requests/form.html",
            pedido=pedido,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            items=items or [{"persona_id": "", "tipo_comida": ""}],
            personas=personas,
            comidas=COMIDAS,
            cupos=cupos,
            errores=errores or {},
            sector_activo=bool(g.current_user.sector.activo),
        ),
        status,
    )


def _items_formulario(formulario):
    personas = formulario.getlist("persona_id")
    comidas = formulario.getlist("tipo_comida")
    if len(personas) != len(comidas):
        return [], {"items": "Completa persona y comida en cada renglón."}

    items = []
    for persona_id, tipo_comida in zip(personas, comidas):
        if persona_id.isdecimal():
            persona_id = int(persona_id)
        items.append(
            {"persona_id": persona_id, "tipo_comida": tipo_comida}
        )
    return items, {}
