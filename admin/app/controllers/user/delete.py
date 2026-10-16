"""Controller para eliminar usuarios sin operaciones asociadas."""
from flask import flash, redirect, url_for, abort

from app.controllers.user import user_bp
from app.database.models import User
from app.services.users.management import ReglaError, eliminar_usuario
from app.utils.decorators import admin_permission_required


@user_bp.post("/<int:user_id>/eliminar")
@admin_permission_required("usuario_destroy")
def eliminar(user_id):
    """Elimina un usuario solo si no tiene operaciones asociadas."""
    usuario = User.find_by_id(user_id)
    if usuario is None:
        abort(404)
    try:
        eliminar_usuario(usuario)
    except ReglaError as e:
        flash(str(e), "error")
    except Exception:
        flash("No fue posible eliminar el usuario. Error interno.", "error")
    else:
        flash("Usuario eliminado correctamente.", "success")
    return redirect(url_for("users.index"))
