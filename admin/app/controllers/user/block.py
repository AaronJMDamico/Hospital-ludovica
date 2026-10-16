"""Controller de usuarios: asignación de rol y bloqueo."""
from flask import flash, redirect, request, url_for, abort

from app.controllers.user import user_bp
from app.database.models import User
from app.services.users import management
from app.services.users.management import ReglaError
from app.utils.decorators import admin_permission_required


@user_bp.post("/<int:user_id>/rol")
@admin_permission_required("rol_asignar")
def cambiar_rol(user_id):
    """Asigna un rol a un usuario. Solo el Administrador tiene el permiso."""
    usuario = User.find_by_id(user_id)
    if usuario is None:
        abort(404)
    try:
        management.asignar_rol(
            usuario,
            request.form.get("rol_id", type=int),
            request.form.get("sector_id", type=int),
        )
        flash("Rol actualizado.", "success")
    except ReglaError as e:
        flash(str(e), "error")
    return redirect(url_for("users.index"))


@user_bp.post("/<int:user_id>/bloqueo")
@admin_permission_required("usuario_bloquear")
def bloqueo(user_id):
    """Bloquea o desbloquea a un usuario según el campo ``accion`` del form."""
    usuario = User.find_by_id(user_id)
    if usuario is None:
        abort(404)
    try:
        if request.form.get("accion") == "desbloquear":
            management.desbloquear(usuario)
            flash("Usuario desbloqueado.", "success")
        else:
            management.bloquear(usuario)
            flash("Usuario bloqueado.", "success")
    except ReglaError as e:
        flash(str(e), "error")
    return redirect(url_for("users.index"))