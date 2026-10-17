"""Controller para editar sectores."""
from flask import abort, flash, redirect, render_template, request, url_for

from app.controllers.sectors import sectors_bp
from app.database.models import Sector
from app.forms.sectors.choices import load_choices
from app.forms.sectors.update import SectorUpdateForm
from app.services.sectors.management import (
    SectorError,
    actualizar_sector,
    jefes_asignados,
)
from app.utils.decorators import admin_permission_required


@sectors_bp.route("/<int:sector_id>/editar", methods=["GET", "POST"])
@admin_permission_required("sector_update")
def editar(sector_id):
    """Edita los datos de un sector y sus Jefes de Servicio."""
    sector = Sector.find_by_id(sector_id)
    if sector is None:
        abort(404)

    form = SectorUpdateForm()
    load_choices(form, sector.id)

    # Pre-rellenar el formulario con los datos actuales del sector
    if request.method == "GET":
        form.nombre.data = sector.nombre
        form.descripcion.data = sector.descripcion or ""
        form.activo.data = "true" if sector.activo else "false"
        form.jefes.data = [jefe.id for jefe in jefes_asignados(sector)]

    if form.validate_on_submit():
        try:
            actualizar_sector(
                sector,
                form.nombre.data,
                form.descripcion.data,
                form.activo.data == "true",
                form.jefes.data,
            )
        except SectorError as e:
            flash(str(e), "error")
        except Exception:
            flash("No fue posible actualizar el sector. Error interno.", "error")
        else:
            flash("El sector se actualizó correctamente.", "success")
            return redirect(url_for("sectors.index"))

    status = 400 if form.is_submitted() else 200
    return render_template("sectors/form.html", form=form, sector=sector), status