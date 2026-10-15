from flask import render_template, flash, redirect, url_for, request

from app.controllers.user import user_bp
from app.extensions import db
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

    # Validar todos los campos y las restricciones de unicidad en el mismo envío.
    form_valid = form.validate_on_submit()
    email_duplicado = False
    dni_duplicado = False
    if form.is_submitted():
        email_data = (form.email.data or "").strip().lower()
        dni_data = (form.dni.data or "").strip()
        email_owner = User.find_by_email(email_data) if email_data else None
        dni_owner = User.find_by_dni(dni_data) if dni_data else None
        email_duplicado = bool(email_owner and email_owner.id != user.id)
        dni_duplicado = bool(dni_owner and dni_owner.id != user.id)

        if email_duplicado:
            form.email.errors.append("El email ya está registrado por otro usuario.")
        if dni_duplicado:
            form.dni.errors.append("El DNI ya está registrado por otro usuario.")

        if not form_valid or email_duplicado or dni_duplicado:
            return render_template("users/update.html", form=form, user=user)

    if form_valid:
        email = form.email.data.strip().lower()
        nombre = form.nombre.data.strip()
        apellido = form.apellido.data.strip()
        dni = form.dni.data
        password = form.password.data
        rol_id = form.rol_id.data
        sector_id = form.sector_id.data
        activo = bool(form.activo.data)

        try:
            rol = management.aplicar_rol(user, rol_id, sector_id)
            management.validar_estado(rol, activo)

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