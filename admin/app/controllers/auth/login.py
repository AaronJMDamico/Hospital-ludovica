"""Controlador de autenticación web (inicio y cierre de sesión)."""
from flask import render_template, redirect, session, Blueprint, url_for, flash
from app.database.models.user import User
from app.forms.auth.login import LoginForm

login_bp = Blueprint("loginController", __name__, url_prefix="/auth")

# Ruta para login
@login_bp.route("/login", methods=["GET", "POST"])
def login():
    """Muestra el formulario de login y autentica al usuario."""

    form = LoginForm()
    if form.validate_on_submit():
        usuario = User.find_by_email(form.email.data)
        correcto = usuario.check_password(form.password.data) if usuario else False

        if not correcto:
            form.email.errors.append("Correo electrónico o contraseña incorrectos")
            return render_template("login.html", form=form), 401

        if not usuario.activo:
            form.email.errors.append("Tu cuenta está desactivada. Contactá al administrador.")
            return render_template("login.html", form=form), 403

        if not usuario.rol or usuario.rol.nombre != "Administrador":
            form.email.errors.append("Solo los usuarios con rol Administrador pueden acceder a este panel.")
            return render_template("login.html", form=form), 403

        session.clear()
        session.permanent = True
        session["user_id"] = usuario.id
        flash("Sesión iniciada correctamente.", "success")

        return redirect(url_for("home.index"))

    return render_template("login.html", form=form)

# Ruta para logout
@login_bp.route("/logout", methods=["POST"])
def logout():
    """Cierra la sesión del usuario y lo redirige al login. Solo acepta POST (con token CSRF) para que un enlace externo no pueda desloguear a un usuario."""

    session.clear()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("loginController.login"))