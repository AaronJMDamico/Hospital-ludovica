"""Controller para la baja lógica de personal."""
from datetime import datetime

from flask import flash, redirect, url_for

from app.controllers.staff import staff_bp
from app.database.models import Staff
from app.extensions import db
from app.utils.decorators import permission_required


@staff_bp.post("/<int:staff_id>/eliminar")
@permission_required("personal_destroy")
def delete(staff_id):
    """Baja lógica: marca al personal como inactivo sin borrar el registro."""
    staff = db.get_or_404(Staff, staff_id)

    if not staff.activo:
        flash("El personal ya se encuentra inactivo.", "info")
        return redirect(url_for("staff.index"))

    try:
        staff.activo = False
        staff.fecha_modificacion = datetime.utcnow()
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash("No fue posible eliminar el personal. Error interno.", "danger")
    else:
        flash("Personal eliminado correctamente.", "success")
    return redirect(url_for("staff.index"))
