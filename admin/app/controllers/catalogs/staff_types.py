"""Controller de tipos de personal: listado, alta, edición y borrado.

"Residente" es estructural: ni se borra ni se renombra (lo decide el
servicio; acá solo se ocultan sus botones). El borrado es solo por
POST (con CSRF).
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app.database.models import StaffType
from app.forms.catalogs.staff_types import StaffTypeForm
from app.services.catalogs.management import (
    CatalogosPermisoError,
    actualizar_tipo_personal,
    crear_tipo_personal,
    eliminar_tipo_personal,
)
from app.services.users.management import ReglaError
from app.extensions import db
from app.utils.decorators import permission_required
from app.utils.decorators import admin_permission_required
from app.utils.paginations import paginate

staff_types_bp = Blueprint("staff_types", __name__, url_prefix="/tipos-personal")


def _protegidos(tipos):
    """IDs que no se pueden tocar: Residente + tipos con personal asociado."""
    en_uso = StaffType.ids_en_uso()
    return {
        t.id for t in tipos
        if t.es_residente() or t.id in en_uso
    }


def _parse_filters(args):
    """Limpia los filtros de búsqueda de tipos de personal.

    Args:
        args: Parámetros de consulta de la petición.

    Returns:
        Diccionario con nombre, requisito de sector y disponibilidad de
        edición y eliminación.
    """
    filtros = {"nombre": args.get("nombre", "").strip()}
    for clave in ("requiere_sector", "editable", "eliminable"):
        valor = args.get(clave, "")
        filtros[clave] = valor if valor in {"1", "0"} else ""
    return filtros


@staff_types_bp.get("/")
@permission_required("tipo_personal_index")
def index():
    """Lista los tipos de personal aplicando los filtros recibidos por URL."""
    filtros = _parse_filters(request.args)
    tipos = StaffType.listar()
    protegidos = _protegidos(tipos)
    consulta = StaffType.listado_ordenado()
    if filtros["nombre"]:
        consulta = consulta.where(db.func.lower(StaffType.nombre).contains(
            filtros["nombre"].lower(), autoescape=True))
    if filtros["requiere_sector"]:
        consulta = consulta.where(
            StaffType.requiere_sector.is_(filtros["requiere_sector"] == "1"))
    for clave in ("editable", "eliminable"):
        if filtros[clave] == "1" and protegidos:
            consulta = consulta.where(StaffType.id.not_in(protegidos))
        elif filtros[clave] == "0":
            consulta = consulta.where(StaffType.id.in_(protegidos))

    parametros = {clave: valor for clave, valor in filtros.items() if valor}
    pagina = paginate(consulta)
    return render_template(
        "staff_types/index.html",
        tipos_personal=pagina.items,
        pagina=pagina,
        protegidos=protegidos,
        filtros=filtros,
        parametros=parametros,
        filtros_activos=any(filtros.values()),
    )


@staff_types_bp.route("/nuevo", methods=["GET", "POST"])
@admin_permission_required("tipo_personal_new")
def nuevo():
    form = StaffTypeForm()
    if form.validate_on_submit():
        try:
            crear_tipo_personal(
                g.current_user,
                form.nombre.data,
                form.requiere_sector.data,
            )
        except ReglaError as e:
            flash(str(e), "error")
        else:
            flash("Tipo de personal creado.", "success")
            return redirect(url_for("staff_types.index"))
    return render_template("staff_types/new.html", form=form)


@staff_types_bp.route("/<int:tipo_id>/editar", methods=["GET", "POST"])
@admin_permission_required("tipo_personal_update")
def editar(tipo_id):
    tipo = StaffType.find_by_id(tipo_id)
    if tipo is None:
        abort(404)
    form = StaffTypeForm(obj=tipo)
    if form.validate_on_submit():
        try:
            actualizar_tipo_personal(
                g.current_user,
                tipo.id,
                form.nombre.data,
                form.requiere_sector.data,
            )
        except ReglaError as e:
            flash(str(e), "error")
        else:
            flash("Tipo de personal actualizado.", "success")
            return redirect(url_for("staff_types.index"))
    return render_template("staff_types/edit.html", form=form, tipo=tipo)


@staff_types_bp.post("/<int:tipo_id>/eliminar")
@admin_permission_required("tipo_personal_destroy")
def eliminar(tipo_id):
    try:
        eliminar_tipo_personal(g.current_user, tipo_id)
    except CatalogosPermisoError:
        abort(403)
    except ReglaError as e:
        flash(str(e), "error")
    else:
        flash("Tipo de personal eliminado.", "success")
    return redirect(url_for("staff_types.index"))
