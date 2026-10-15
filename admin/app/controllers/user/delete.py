"""Controller para eliminar usuarios sin operaciones asociadas."""
from flask import flash, redirect, url_for

from app.controllers.user import user_bp
from app.database.models import User
from app.extensions import db
from app.services.users.management import ReglaError, eliminar_usuario
from app.utils.decorators import admin_permission_required


@user_bp.post("/<int:user_id>/eliminar")
@admin_permission_required("usuario_destroy")
def eliminar(user_id):
    """Elimina un usuario solo si no tiene operaciones asociadas."""
    usuario = db.get_or_404(User, user_id)
    try:
        eliminar_usuario(usuario)
    except ReglaError as e:
        flash(str(e), "error")
    else:
        flash("Usuario eliminado correctamente.", "success")
    return redirect(url_for("users.index"))
