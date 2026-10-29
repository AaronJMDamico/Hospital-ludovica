"""Controller de tipos de menú: listado, alta, edición y borrado.

El borrado es solo por POST (con CSRF) y el servicio rechaza los tipos
en uso en personal, pedidos o entregas.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app.database.models import MenuType
from app.forms.catalogs.menu_types import MenuTypeForm
from app.services.catalogs.management import (
    CatalogosPermisoError,
    actualizar_tipo_menu,
    crear_tipo_menu,
    eliminar_tipo_menu,
)
from app.services.users.management import ReglaError
from app.extensions import db
from app.utils.decorators import permission_required
from app.utils.decorators import admin_permission_required
from app.utils.paginations import paginate

menu_types_bp = Blueprint("menu_types", __name__, url_prefix="/tipos-menu")


def _parse_filters(args):
    """Limpia los filtros de búsqueda de tipos de menú.

    Args:
        args: Parámetros de consulta de la petición.

    Returns:
        Diccionario con nombre parcial y estado de posibilidad de baja.
    """
    eliminable = args.get("eliminable", "")
    return {
        "nombre": args.get("nombre", "").strip(),
        "eliminable": eliminable if eliminable in {"1", "0"} else "",
    }


@menu_types_bp.get("/")
@permission_required("tipo_menu_index")
def index():
    """Lista los tipos de menú aplicando los filtros recibidos por URL."""
    filtros = _parse_filters(request.args)
    consulta = MenuType.listado_ordenado()
    ids_no_eliminables = MenuType.ids_en_uso()
    if filtros["nombre"]:
        consulta = consulta.where(db.func.lower(MenuType.nombre).contains(
            filtros["nombre"].lower(), autoescape=True))
    if filtros["eliminable"] == "1" and ids_no_eliminables:
        consulta = consulta.where(MenuType.id.not_in(ids_no_eliminables))
    elif filtros["eliminable"] == "0":
        consulta = consulta.where(MenuType.id.in_(ids_no_eliminables))

    parametros = {clave: valor for clave, valor in filtros.items() if valor}
    pagina = paginate(consulta)
    return render_template(
        "menu_types/index.html",
        tipos_menu=pagina.items,
        pagina=pagina,
        no_eliminables=ids_no_eliminables,
        filtros=filtros,
        parametros=parametros,
        filtros_activos=any(filtros.values()),
    )


@menu_types_bp.route("/nuevo", methods=["GET", "POST"])
@admin_permission_required("tipo_menu_new")
def nuevo():
    form = MenuTypeForm()
    if form.validate_on_submit():
        try:
            crear_tipo_menu(g.current_user, form.nombre.data)
        except ReglaError as e:
            flash(str(e), "error")
        else:
            flash("Tipo de menú creado.", "success")
            return redirect(url_for("menu_types.index"))
    return render_template("menu_types/new.html", form=form)


@menu_types_bp.route("/<int:tipo_id>/editar", methods=["GET", "POST"])
@admin_permission_required("tipo_menu_update")
def editar(tipo_id):
    tipo = MenuType.find_by_id(tipo_id)
    if tipo is None:
        abort(404)
    form = MenuTypeForm(obj=tipo)
    if form.validate_on_submit():
        try:
            actualizar_tipo_menu(g.current_user, tipo.id, form.nombre.data)
        except ReglaError as e:
            flash(str(e), "error")
        else:
            flash("Tipo de menú actualizado.", "success")
            return redirect(url_for("menu_types.index"))
    return render_template("menu_types/edit.html", form=form, tipo=tipo)


@menu_types_bp.post("/<int:tipo_id>/eliminar")
@admin_permission_required("tipo_menu_destroy")
def eliminar(tipo_id):
    try:
        eliminar_tipo_menu(g.current_user, tipo_id)
    except CatalogosPermisoError:
        abort(403)
    except ReglaError as e:
        flash(str(e), "error")
    else:
        flash("Tipo de menú eliminado.", "success")
    return redirect(url_for("menu_types.index"))
