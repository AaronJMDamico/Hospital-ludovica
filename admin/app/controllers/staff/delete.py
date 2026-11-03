"""Controller para la baja lógica de personal."""

from flask import flash, redirect, url_for
from app.controllers.staff import staff_bp
from app.database.models import Staff
from app.services.staff.management import deactivate_staff
from app.utils.decorators import permission_required


@staff_bp.post("/<int:staff_id>/eliminar")
@permission_required("personal_destroy")
def delete(staff_id):
    """Realiza la baja lógica de un miembro del personal."""
    staff = Staff.obtener_o_404(staff_id)
    try:
        dado_de_baja = deactivate_staff(staff)
    except Exception:
        flash("No fue posible eliminar el personal. Error interno.", "danger")
        return redirect(url_for("staff.index"))

    if not dado_de_baja:
        flash("El personal ya se encuentra inactivo.", "info")
    else:
        flash("Personal eliminado correctamente.", "success")
    return redirect(url_for("staff.index"))