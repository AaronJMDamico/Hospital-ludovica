from flask import render_template, redirect, session, url_for
from app.database.models.user import User
from app.forms.auth.login import LoginForm

def login():
    form = LoginForm()
    if form.validate_on_submit():

        email = form.data.strip().lower()
        usuario = User.find_by_email(email)
        correcto = usuario.check_password(form.password.data) if usuario else False

        if not correcto:
            form.email.errors.append("Correo electrónico o contraseña incorrectos")
            return render_template("login.html", form=form)

        return redirect("/")
    
    return render_template("login.html", form=form)

def logout():
    session.clear()
    return redirect("/login")