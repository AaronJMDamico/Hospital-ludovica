"""Controller para la baja lógica de personal."""

from flask import flash, redirect, url_for

from app.controllers.staff import staff_bp
from app.database.models import Staff

from app.utils.decorators import permission_required


@staff_bp.post("/<int:staff_id>/eliminar")
@permission_required("personal_destroy")
def delete(staff_id):
    staff = Staff.obtener_o_404(staff_id)

    if not staff.activo:
        flash("El personal ya se encuentra inactivo.", "info")
        return redirect(url_for("staff.index"))

    try:
        staff.dar_de_baja()
    except Exception:
        flash("No fue posible eliminar el personal. Error interno.", "danger")
    else:
        flash("Personal eliminado correctamente.", "success")
    return redirect(url_for("staff.index"))