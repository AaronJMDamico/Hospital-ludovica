"""Controller para eliminar sectores sin registros asociados."""
from flask import abort, flash, redirect, url_for

from app.controllers.sectors import sectors_bp
from app.database.models import Sector
from app.services.sectors.management import eliminar_sector, SectorError
from app.utils.decorators import admin_permission_required


@sectors_bp.post("/<int:sector_id>/eliminar")
@admin_permission_required("sector_destroy")
def eliminar(sector_id):
    """Elimina un sector solo si no tiene registros asociados."""
    sector = Sector.find_by_id(sector_id)
    if sector is None:
        abort(404)
    nombre = sector.nombre
    try:
        eliminar_sector(sector)
    except SectorError as e:
        flash(str(e), "error")
        return redirect(url_for("sectors.mostrar", sector_id=sector_id))
    except Exception:
        flash("No fue posible eliminar el sector. Error interno.", "error")
        return redirect(url_for("sectors.mostrar", sector_id=sector_id))

    flash(f"El sector {nombre} se eliminó correctamente.", "success")
    return redirect(url_for("sectors.index"))