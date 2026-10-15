"""Controlador de sectores."""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy.orm import selectinload

from app.database.models import Role, User
from app.database.models.sector import Sector
from app.extensions import db
from app.services.sectors.management import (
    SectorError,
    actualizar_sector,
    crear_sector,
    eliminar_sector,
)
from app.utils.decorators import permission_required
from app.utils.paginations import paginate


sectors_bp = Blueprint("sectors", __name__, url_prefix="/sectores")


def _require_sector_admin():
    if g.current_user.rol.nombre != "Administrador":
        abort(403)


def _jefes_disponibles(sector_id=None):
    stmt = (
        db.select(User)
        .join(Role, User.rol_id == Role.id)
        .where(
            Role.nombre == "Jefe de Servicio",
            db.or_(User.sector_id.is_(None), User.sector_id == sector_id)
            if sector_id is not None
            else User.sector_id.is_(None),
        )
        .order_by(User.apellido, User.nombre, User.id)
    )
    return db.session.scalars(stmt).all()


def _render_sector_form(sector, form_data, error=None, status=200):
    if hasattr(form_data, "getlist"):
        jefes_seleccionados = form_data.getlist("jefes")
    else:
        jefes_seleccionados = form_data.get("jefes", [])
    return (
        render_template(
            "sectors/form.html",
            sector=sector,
            form_data=form_data,
            jefes_seleccionados=jefes_seleccionados,
            error=error,
            jefes_disponibles=_jefes_disponibles(
                sector.id if sector is not None else None
            ),
        ),
        status,
    )


def _procesar_formulario_sector(sector):
    nombre = request.form.get("nombre", "")
    descripcion = request.form.get("descripcion", "")
    activo_raw = request.form.get("activo", "")
    jefe_ids_raw = request.form.getlist("jefes")

    if activo_raw not in ("true", "false"):
        return _render_sector_form(
            sector,
            request.form,
            "Selecciona si el sector estará activo o inactivo.",
            400,
        )
    if any(not valor.isdecimal() for valor in jefe_ids_raw):
        return _render_sector_form(
            sector,
            request.form,
            "La selección de Jefes de Servicio no es válida.",
            400,
        )

    try:
        jefe_ids = [int(valor) for valor in jefe_ids_raw]
        activo = activo_raw == "true"
        if sector is None:
            crear_sector(nombre, descripcion, activo, jefe_ids)
            mensaje = "El sector se creó correctamente."
        else:
            actualizar_sector(sector, nombre, descripcion, activo, jefe_ids)
            mensaje = "El sector se actualizó correctamente."
    except SectorError as exc:
        return _render_sector_form(sector, request.form, str(exc), 400)

    flash(mensaje, "success")
    return redirect(url_for("sectors.index"))


@sectors_bp.get("/")
@permission_required("sector_index")
def index():
    _require_sector_admin()

    nombre = request.args.get("nombre", "").strip()
    estado = request.args.get("estado", "")
    jefe = request.args.get("jefe", "")
    ordenar = request.args.get("ordenar", "nombre")
    sentido = request.args.get("sentido", "asc")

    if estado not in ("", "activo", "inactivo"):
        abort(400, description="El filtro de estado no es válido.")
    if ordenar not in ("nombre", "fecha_creacion"):
        abort(400, description="El criterio de orden no es válido.")
    if sentido not in ("asc", "desc"):
        abort(400, description="El sentido del orden no es válido.")
    if jefe and not jefe.isdecimal():
        abort(400, description="El filtro de Jefe de Servicio no es válido.")

    stmt = db.select(Sector)
    if nombre:
        stmt = stmt.where(Sector.nombre.ilike(f"%{nombre}%"))
    if estado:
        stmt = stmt.where(Sector.activo.is_(estado == "activo"))
    if jefe:
        stmt = stmt.where(
            Sector.usuarios.any(
                db.and_(
                    User.id == int(jefe),
                    User.rol.has(Role.nombre == "Jefe de Servicio"),
                )
            )
        )

    columna_orden = (
        Sector.fecha_creacion if ordenar == "fecha_creacion" else Sector.nombre
    )
    criterio = columna_orden.asc() if sentido == "asc" else columna_orden.desc()
    desempate = Sector.id.asc() if sentido == "asc" else Sector.id.desc()
    stmt = stmt.options(
        selectinload(Sector.usuarios).joinedload(User.rol)
    ).order_by(criterio, desempate)
    pagina = paginate(stmt)
    jefes = db.session.scalars(
        db.select(User)
        .join(Role, User.rol_id == Role.id)
        .where(Role.nombre == "Jefe de Servicio", User.sector_id.is_not(None))
        .order_by(User.apellido, User.nombre, User.id)
    ).all()

    return render_template(
        "sectors/index.html",
        sectores=pagina.items,
        pagina=pagina,
        nombre_filtro=nombre,
        estado_filtro=estado,
        jefe_filtro=jefe,
        ordenar=ordenar,
        sentido=sentido,
        jefes=jefes,
    )


@sectors_bp.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    _require_sector_admin()
    if request.method == "POST":
        return _procesar_formulario_sector(None)
    return _render_sector_form(
        None,
        {"nombre": "", "descripcion": "", "activo": "true", "jefes": []},
    )


@sectors_bp.route("/<int:sector_id>/editar", methods=["GET", "POST"])
@permission_required("sector_update")
def editar(sector_id):
    _require_sector_admin()
    sector = db.session.get(Sector, sector_id)
    if sector is None:
        abort(404)
    if request.method == "POST":
        return _procesar_formulario_sector(sector)
    return _render_sector_form(
        sector,
        {
            "nombre": sector.nombre,
            "descripcion": sector.descripcion or "",
            "activo": "true" if sector.activo else "false",
            "jefes": [
                str(usuario.id)
                for usuario in sector.usuarios
                if usuario.rol.nombre == "Jefe de Servicio"
            ],
        },
    )


@sectors_bp.get("/<int:sector_id>")
@permission_required("sector_show")
def mostrar(sector_id):
    _require_sector_admin()
    sector = db.session.scalar(
        db.select(Sector)
        .options(selectinload(Sector.usuarios).joinedload(User.rol))
        .where(Sector.id == sector_id)
    )
    if sector is None:
        abort(404)
    tiene_asociados = bool(
        sector.usuarios or sector.personal or sector.pedidos or sector.cupos
    )
    return render_template(
        "sectors/show.html",
        sector=sector,
        tiene_asociados=tiene_asociados,
    )


@sectors_bp.post("/<int:sector_id>/eliminar")
@permission_required("sector_destroy")
def eliminar(sector_id):
    _require_sector_admin()
    sector = db.session.get(Sector, sector_id)
    if sector is None:
        abort(404)
    try:
        nombre = sector.nombre
        eliminar_sector(sector)
    except SectorError as exc:
        flash(str(exc), "error")
        return redirect(url_for("sectors.mostrar", sector_id=sector_id))

    flash(f"El sector {nombre} se eliminó correctamente.", "success")
    return redirect(url_for("sectors.index"))
