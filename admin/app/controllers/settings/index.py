"""Controller de parámetros del sistema: ver y editar ajustes."""
from flask import abort, flash, g, redirect, render_template, url_for

from app.controllers.settings import settings_bp
from app.forms.settings.configuration import SettingsForm
from app.services.settings.configuration import (
    AjustesError,
    AjustesPermisoError,
    actualizar_ajustes,
    obtener_ajustes,
)
from app.utils.decorators import admin_permission_required


@settings_bp.route("/", methods=["GET", "POST"])
@admin_permission_required("configuracion_show")
def index():
    """Muestra y procesa el formulario de parámetros generales del sistema."""
    puede_editar = g.current_user.has_permission("configuracion_update")
    form = SettingsForm(obj=obtener_ajustes())
    if form.validate_on_submit():
        try:
            actualizar_ajustes(
                g.current_user,
                items_por_pagina=form.items_por_pagina.data,
                sitio_en_mantenimiento=form.sitio_en_mantenimiento.data,
                mensaje_mantenimiento=form.mensaje_mantenimiento.data,
            )
        except AjustesPermisoError:
            abort(403)
        except AjustesError as e:
            flash(str(e), "error")
        else:
            flash("Ajustes actualizados correctamente.", "success")
            return redirect(url_for("settings.index"))
    return render_template("settings/index.html", form=form, puede_editar=puede_editar)
