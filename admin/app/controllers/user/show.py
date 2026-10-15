"""Controller para consultar el detalle de un usuario."""
from flask import abort, render_template

from app.controllers.user import user_bp
from app.database.models import User
from app.utils.decorators import admin_permission_required


@user_bp.get("/<int:user_id>")
@admin_permission_required("usuario_show")
def show(user_id):
    """Muestra los datos no sensibles de un usuario."""
    usuario = User.find_by_id(user_id)
    if usuario is None:
        abort(404)
    return render_template("users/show.html", user=usuario)