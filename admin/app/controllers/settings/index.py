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
    """Muestra y procesa el formulario de parámetros generales.

    Returns:
        La página de ajustes o una redirección posterior al guardado.
    """
    puede_editar = g.current_user.has_permission("configuracion_update")
    form = SettingsForm(obj=obtener_ajustes())
    if form.validate_on_submit():
        try:
            actualizar_ajustes(
                g.current_user,
                items_por_pagina=form.items_por_pagina.data,
                sitio_en_mantenimiento=form.sitio_en_mantenimiento.data,
                mensaje_mantenimiento=form.mensaje_mantenimiento.data,
                horario_desayuno_inicio=form.horario_desayuno_inicio.data,
                horario_desayuno_fin=form.horario_desayuno_fin.data,
                horario_almuerzo_inicio=form.horario_almuerzo_inicio.data,
                horario_almuerzo_fin=form.horario_almuerzo_fin.data,
                horario_merienda_inicio=form.horario_merienda_inicio.data,
                horario_merienda_fin=form.horario_merienda_fin.data,
                horario_cena_inicio=form.horario_cena_inicio.data,
                horario_cena_fin=form.horario_cena_fin.data,
                horario_corte=form.horario_corte.data,
            )
        except AjustesPermisoError:
            abort(403)
        except AjustesError as e:
            if e.campo:
                getattr(form, e.campo).errors.append(str(e))
            else:
                flash(str(e), "error")
        except Exception:
            flash("No fue posible actualizar los ajustes. Error interno.", "error")
        else:
            flash("Ajustes actualizados correctamente.", "success")
            return redirect(url_for("settings.index"))
    return render_template("settings/index.html", form=form, puede_editar=puede_editar)
