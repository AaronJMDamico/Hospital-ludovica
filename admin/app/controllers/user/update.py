"""Controlador para la edición de usuarios."""
from flask import render_template, flash, redirect, url_for, request

from app.controllers.user import user_bp
from app.database.models.user import User
from app.forms.user.update import UserUpdateForm
from app.forms.user.choices import load_choices
from app.services.users import management
from app.services.users.management import ReglaError
from app.utils.decorators import admin_permission_required


@user_bp.route("/editar/<int:user_id>", methods=["GET", "POST"])
@admin_permission_required("usuario_update")
def update_user(user_id):
    """Actualiza los datos de un usuario existente."""
    user = User.find_by_id(user_id)

    if not user:
        flash("Usuario no encontrado.", "error")
        return redirect(url_for("users.index"))

    form = UserUpdateForm()
    load_choices(form)

    # Pre-rellenar el formulario con los datos actuales del usuario
    if request.method == "GET":
        form.email.data = user.email
        form.nombre.data = user.nombre
        form.apellido.data = user.apellido
        form.dni.data = user.dni
        form.rol_id.data = user.rol_id
        form.sector_id.data = user.sector_id
        form.activo.data = int(user.activo)

    if form.validate_on_submit():
        try:
            management.actualizar_usuario(
                user,
                email=form.email.data,
                nombre=form.nombre.data,
                apellido=form.apellido.data,
                dni=form.dni.data,
                password=form.password.data,
                rol_id=form.rol_id.data,
                sector_id=form.sector_id.data,
                activo=bool(form.activo.data),
            )
        except ReglaError as e:
            if e.campo:
                getattr(form, e.campo).errors.append(str(e))
            else:
                flash(str(e), "error")
        except Exception:
            flash("No fue posible actualizar el usuario. Error interno.", "error")
        else:
            flash("Usuario actualizado correctamente.", "success")
            return redirect(url_for("users.index"))

    return render_template("users/update.html", form=form, user=user)