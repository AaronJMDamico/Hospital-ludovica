from flask import render_template, flash, redirect, url_for, request

from app.controllers.user import user_bp
from app.extensions import db
from app.database.models.user import User
from app.forms.user.update import UserUpdateForm
from app.services.helpers import load_choices
from app.services import user_admin
from app.services.user_admin import ReglaError
from app.utils.decorators import permission_required


@user_bp.route("/editar/<int:user_id>", methods=["GET", "POST"])
@permission_required("usuario_update")
def update_user(user_id):
    """Actualiza los datos de un usuario existente."""
    user = User.find_by_id(user_id)

    if not user:
        flash("Usuario no encontrado.", "danger")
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

    # Validar y procesar el formulario al enviarlo
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        nombre = form.nombre.data.strip()
        apellido = form.apellido.data.strip()
        dni = form.dni.data
        password = form.password.data
        rol_id = form.rol_id.data
        sector_id = form.sector_id.data
        activo = bool(form.activo.data)

        existing_user = User.find_by_email(email)
        if existing_user and existing_user.id != user.id:
            form.email.errors.append("El email ya está registrado por otro usuario.")
            return render_template("users/update.html", form=form, user=user)

        existing = User.find_by_dni(dni)
        if existing and existing.id != user.id:
            form.dni.errors.append("El DNI ya está registrado por otro usuario.")
            return render_template("users/update.html", form=form, user=user)

        try:
            rol = user_admin.aplicar_rol(user, rol_id, sector_id)
            user_admin.validar_estado(rol, activo)

            user.email = email
            user.nombre = nombre
            user.apellido = apellido
            user.dni = dni
            user.activo = activo

            if password and password.strip():
                user.set_password(password)

            db.session.commit()

        except ReglaError as e:
            db.session.rollback()
            flash(str(e), "error")
            return render_template("users/update.html", form=form, user=user)
        except Exception as e:
            db.session.rollback()
            flash("No fue posible actualizar el usuario. Error interno.", "danger")
            return render_template("users/update.html", form=form, user=user)

        flash("Usuario actualizado correctamente.", "success")
        return redirect(url_for("users.index"))

    return render_template("users/update.html", form=form, user=user)