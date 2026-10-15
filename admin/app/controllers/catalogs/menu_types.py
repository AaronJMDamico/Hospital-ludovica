"""Controller de tipos de menú: listado, alta, edición y borrado.

El borrado es solo por POST (con CSRF) y el servicio rechaza los tipos
en uso en personal, pedidos o entregas.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, url_for

from app.database.models import DeliveryDetail, MenuType, RequestDetail, Staff
from app.extensions import db
from app.forms.catalogs.menu_types import MenuTypeForm
from app.services.catalogs.management import (
    CatalogosPermisoError,
    actualizar_tipo_menu,
    crear_tipo_menu,
    eliminar_tipo_menu,
)
from app.services.users.management import ReglaError
from app.utils.decorators import permission_required
from app.utils.decorators import admin_permission_required
from app.utils.paginations import paginate

menu_types_bp = Blueprint("menu_types", __name__, url_prefix="/tipos-menu")


def _en_uso():
    """IDs de tipos de menú referenciados en personal, pedidos o entregas."""
    ids = set(db.session.scalars(db.select(Staff.tipo_menu_id).distinct()))
    ids |= set(db.session.scalars(db.select(RequestDetail.tipo_menu_id).distinct()))
    ids |= set(db.session.scalars(db.select(DeliveryDetail.tipo_menu_id).distinct()))
    return ids


@menu_types_bp.get("/")
@permission_required("tipo_menu_index")
def index():
    pagina = paginate(db.select(MenuType).order_by(MenuType.nombre))
    return render_template(
        "menu_types/index.html",
        tipos_menu=pagina.items,
        pagina=pagina,
        no_eliminables=_en_uso(),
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
    tipo = db.get_or_404(MenuType, tipo_id)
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
