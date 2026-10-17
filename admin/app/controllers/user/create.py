"""Controller para la creación de usuarios."""
from flask import render_template, flash, redirect, url_for

from app.controllers.user import user_bp
from app.forms.user.create import UserCreateForm
from app.forms.user.choices import load_choices
from app.services.users import management
from app.services.users.management import ReglaError
from app.utils.decorators import admin_permission_required


@user_bp.route("/nuevo", methods=["GET", "POST"])
@admin_permission_required("usuario_new")
def create():
    """Crea un nuevo usuario."""
    form = UserCreateForm()
    load_choices(form)

    if form.validate_on_submit():
        try:
            management.crear_usuario(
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
            flash("No fue posible crear el usuario. Error interno.", "error")
        else:
            flash("Usuario creado correctamente.", "success")
            return redirect(url_for("users.index"))

    return render_template("users/create.html", form=form)