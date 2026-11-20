"""Controlador para eliminar o desactivar personal."""

from flask import flash, g, redirect, url_for
from app.controllers.staff import staff_bp
from app.database.models import Staff
from app.services.staff.management import deactivate_staff
from app.utils.decorators import permission_required


@staff_bp.post("/<int:staff_id>/eliminar")
@permission_required("personal_destroy")
def delete(staff_id):
    """Elimina físicamente o desactiva un miembro del personal según su historial."""
    staff = Staff.obtener_o_404(staff_id)
    try:
        tenia_historial = deactivate_staff(staff, g.current_user.id)
    except Exception:
        flash("No fue posible eliminar el personal. Error interno.", "error")
        return redirect(url_for("staff.index"))

    if tenia_historial:
        flash("El personal tiene registros asociados y fue marcado como inactivo.", "info")
    else:
        flash("Personal eliminado correctamente.", "success")
    return redirect(url_for("staff.index"))