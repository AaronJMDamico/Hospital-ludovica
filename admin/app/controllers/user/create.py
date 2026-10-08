from flask import render_template, flash, redirect, url_for

from app.controllers.user import user_bp
from app.extensions import db
from app.database.models.user import User
from app.forms.user.create import UserCreateForm
from app.services.helpers import load_choices
from app.utils.decorators import permission_required

@user_bp.route('/nuevo', methods=['GET', 'POST'])
@permission_required("usuario_new")
def create():
    """Crea un nuevo usuario."""
    form = UserCreateForm()
    load_choices(form)

    if form.validate_on_submit():

        email = form.email.data.strip().lower()
        nombre = form.nombre.data.strip()
        apellido = form.apellido.data.strip()
        dni = form.dni.data.strip()
        password = form.password.data
        rol_id = form.rol_id.data
        sector_id = form.sector_id.data

        if User.find_by_email(email):
            form.email.errors.append("El email ya está registrado.")
            return render_template("users/create.html", form=form)

        if User.find_by_dni(dni):
            form.dni.errors.append("El DNI ya está registrado.")
            return render_template("users/create.html", form=form)

        try:
            User.create(
                email=email,
                nombre=nombre,
                apellido=apellido,
                dni=dni,
                password=password,
                rol_id=rol_id,
                sector_id=sector_id
            )

        except Exception as e:
            db.session.rollback()
            flash("No fue posible crear el usuario. Error interno.", "danger")
            return render_template("users/create.html", form=form)

        flash("Usuario creado correctamente.", "success")
        return redirect(url_for("users.index"))

    return render_template("users/create.html", form=form)