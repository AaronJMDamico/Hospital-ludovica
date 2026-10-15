"""Controller de tipos de personal: listado, alta, edición y borrado.

"Residente" es estructural: ni se borra ni se renombra (lo decide el
servicio; acá solo se ocultan sus botones). El borrado es solo por
POST (con CSRF).
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, url_for

from app.database.models import Staff, StaffType
from app.extensions import db
from app.forms.catalogs.staff_types import StaffTypeForm
from app.services.catalogs.management import (
    RESIDENTE,
    CatalogosPermisoError,
    actualizar_tipo_personal,
    crear_tipo_personal,
    eliminar_tipo_personal,
)
from app.services.users.management import ReglaError
from app.utils.decorators import permission_required
from app.utils.decorators import admin_permission_required
from app.utils.paginations import paginate

staff_types_bp = Blueprint("staff_types", __name__, url_prefix="/tipos-personal")


def _protegidos(tipos):
    """IDs que no se pueden tocar: Residente + tipos con personal asociado."""
    en_uso = set(db.session.scalars(
        db.select(Staff.tipo_personal_id).distinct()))
    return {
        t.id for t in tipos
        if t.nombre.strip().lower() == RESIDENTE or t.id in en_uso
    }


@staff_types_bp.get("/")
@permission_required("tipo_personal_index")
def index():
    pagina = paginate(db.select(StaffType).order_by(StaffType.nombre))
    return render_template(
        "staff_types/index.html",
        tipos_personal=pagina.items,
        pagina=pagina,
        protegidos=_protegidos(pagina.items),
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
    tipo = db.get_or_404(StaffType, tipo_id)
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
