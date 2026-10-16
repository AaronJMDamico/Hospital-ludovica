"""Interfaz web para que el Jefe de Servicio gestione sus pedidos."""
from datetime import date

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy.orm import joinedload, selectinload

from app.database.models import Quota, Sector, User
from app.extensions import db
from app.services.api import requests as servicio
from app.services.api.requests import ErrorPedido
from app.utils.api.validators.requests import (
    validar_actualizacion_pedido,
    validar_creacion_pedidos,
    validar_filtros_pedidos,
)

requests_bp = Blueprint("requests", __name__, url_prefix="/pedidos")
COMIDAS = ("Desayuno", "Almuerzo", "Merienda", "Cena")


def _sector_jefe():
    if g.current_user.rol.nombre != "Jefe de Servicio":
        abort(403)
    if g.current_user.sector_id is None:
        abort(403)
    return g.current_user.sector_id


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


@requests_bp.get("/sector")
def mi_sector():
    """Consulta la ficha del sector asociado al Jefe autenticado."""
    sector_id = _sector_jefe()
    sector = db.session.scalar(
        db.select(Sector)
        .where(Sector.id == sector_id)
        .options(selectinload(Sector.usuarios).joinedload(User.rol))
    )
    if sector is None:
        abort(404)
    jefes = [
        usuario
        for usuario in sector.usuarios
        if usuario.rol.nombre == "Jefe de Servicio"
    ]
    return render_template(
        "requests/sector.html",
        sector=sector,
        jefes=jefes,
    )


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


@requests_bp.get("/<int:request_id>")
def mostrar(request_id):
    """Consulta un pedido del sector del usuario autenticado."""
    sector_id = _sector_jefe()
    try:
        pedido = servicio.obtener_pedido(sector_id, request_id)
    except ErrorPedido:
        abort(404)
    return render_template("requests/show.html", pedido=pedido)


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
