"""Controlador para crear sectores"""
from flask import flash, redirect, render_template, url_for

from app.controllers.sectors import sectors_bp
from app.forms.sectors.create import SectorCreateForm
from app.forms.sectors.choices import load_choices
from app.services.sectors.management import SectorError, crear_sector
from app.utils.decorators import admin_permission_required


@sectors_bp.route("/nuevo", methods=["GET", "POST"])
@admin_permission_required("sector_new")
def nuevo():
    """Crea un sector y le asigna Jefes de Servicio."""
    form = SectorCreateForm()
    load_choices(form)

    if form.validate_on_submit():
        try:
            crear_sector(
                form.nombre.data,
                form.descripcion.data,
                form.activo.data == "true",
                form.jefes.data,
            )
        except SectorError as e:
            flash(str(e), "error")
        except Exception:
            flash("No fue posible crear el sector. Error interno.", "error")
        else:
            flash("El sector se creó correctamente.", "success")
            return redirect(url_for("sectors.index"))

    status = 400 if form.is_submitted() else 200
    return render_template("sectors/form.html", form=form, sector=None), status