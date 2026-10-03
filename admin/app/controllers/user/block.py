"""Controller de usuarios: asignación de rol y bloqueo."""
from flask import Blueprint, flash, redirect, request, url_for

from app.database.models import User
from app.extensions import db
from app.services import user_admin
from app.services.user_admin import ReglaError
from app.utils.decorators import permission_required


block_bp  = Blueprint("users_block", __name__, url_prefix="/usuarios")


@block_bp.post("/<int:user_id>/rol")
@permission_required("rol_asignar")
def cambiar_rol(user_id):
    """Asigna un rol a un usuario. Solo el Administrador tiene el permiso."""
    usuario = db.get_or_404(User, user_id)
    try:
        user_admin.asignar_rol(
            usuario,
            request.form.get("rol_id", type=int),
            request.form.get("sector_id", type=int),
        )
        flash("Rol actualizado.", "success")
    except ReglaError as e:
        flash(str(e), "error")
    return redirect(url_for("users.index"))


@block_bp.post("/<int:user_id>/bloqueo")
@permission_required("usuario_bloquear")
def bloqueo(user_id):
    """Bloquea o desbloquea a un usuario según el campo ``accion`` del form."""
    usuario = db.get_or_404(User, user_id)
    try:
        if request.form.get("accion") == "desbloquear":
            user_admin.desbloquear(usuario)
            flash("Usuario desbloqueado.", "success")
        else:
            user_admin.bloquear(usuario)
            flash("Usuario bloqueado.", "success")
    except ReglaError as e:
        flash(str(e), "error")
    return redirect(url_for("users.index"))