from flask import render_template, redirect, session, abort, blueprints
from app.database.models.user import User
from app.forms.auth.login import LoginForm

login_bp = blueprints.Blueprint("loginController", __name__, url_prefix="/auth")

# Ruta para login
@login_bp.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        usuario = User.find_by_email(form.email.data)
        correcto = usuario.check_password(form.password.data) if usuario else False

        if not correcto:
            form.email.errors.append("Correo electrónico o contraseña incorrectos")
            return render_template("login.html", form=form), 401

        if not usuario.activo:
            abort (403, "Tu cuenta ha sido desactivada. Por favor, contacta al administrador para más información.")

        session.permanent = True
        session["user_id"] = usuario.id
        session["nombre"] = usuario.nombre
        session["apellido"] = usuario.apellido

        return redirect("/")

    return render_template("login.html", form=form)

# Ruta para logout
@login_bp.route("/logout")
def logout():
    session.clear()
    return redirect("/login")