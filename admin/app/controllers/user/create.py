from flask import render_template, flash, redirect, url_for

from app.controllers.user import user_bp
from app.extensions import db
from app.database.models.user import User
from app.database.models.role import Role
from app.forms.user.create import UserCreateForm
from app.forms.user.choices import load_choices
from app.services.users import management
from app.services.users.management import ReglaError
from app.utils.decorators import admin_permission_required

@user_bp.route('/nuevo', methods=['GET', 'POST'])
@admin_permission_required("usuario_new")
def create():
    """Crea un nuevo usuario."""
    form = UserCreateForm()
    load_choices(form)
    form_valid = form.validate_on_submit()
    email_duplicado = False
    dni_duplicado = False

    if form.is_submitted():
        email_data = (form.email.data or "").strip().lower()
        dni_data = (form.dni.data or "").strip()
        email_duplicado = bool(email_data and User.find_by_email(email_data))
        dni_duplicado = bool(dni_data and User.find_by_dni(dni_data))

        if email_duplicado:
            form.email.errors.append("El email ya está registrado.")
        if dni_duplicado:
            form.dni.errors.append("El DNI ya está registrado.")

        if not form_valid or email_duplicado or dni_duplicado:
            return render_template("users/create.html", form=form)

        email = form.email.data.strip().lower()
        nombre = form.nombre.data.strip()
        apellido = form.apellido.data.strip()
        dni = form.dni.data.strip()
        password = form.password.data
        rol_id = form.rol_id.data
        sector_id = form.sector_id.data
        activo = bool(form.activo.data)

        rol = db.session.get(Role, rol_id)
        if rol is None:
            form.rol_id.errors.append("El rol seleccionado no existe.")
            return render_template("users/create.html", form=form)
        if rol.nombre == management.ROL_JEFE:
            if not sector_id:
                flash("Un Jefe de Servicio debe tener un sector.", "error")
                return render_template("users/create.html", form=form)
        else:
            sector_id = None
        try:
            management.validar_estado(rol, activo)
        except ReglaError as e:
            flash(str(e), "error")
            return render_template("users/create.html", form=form)

        try:
            User.create(
                email=email,
                nombre=nombre,
                apellido=apellido,
                dni=dni,
                password=password,
                rol_id=rol_id,
                sector_id=sector_id,
                activo=activo,
            )

        except Exception as e:
            db.session.rollback()
            flash("No fue posible crear el usuario. Error interno.", "danger")
            return render_template("users/create.html", form=form)

        flash("Usuario creado correctamente.", "success")
        return redirect(url_for("users.index"))

    return render_template("users/create.html", form=form)