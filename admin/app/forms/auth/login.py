"""Formulario de inicio de sesión para la aplicación privada."""
from flask_wtf import FlaskForm
from wtforms import EmailField, PasswordField
from wtforms.validators import DataRequired, Email, Length


class LoginForm(FlaskForm):
    """Formulario de inicio de sesión de la aplicación privada."""

    email = EmailField('Email',
                       validators=[DataRequired("Este campo es obligatorio"),
                                   Email("El campo debe ser un correo electrónico"),
                                   Length(max=120)],
                       filters=[lambda v: v.strip().lower() if v else v],
                       render_kw={"maxlength": 120},
                       description='ejemplo@correo.com')

    password = PasswordField('Contraseña',
                             validators=[DataRequired("Este campo es obligatorio"),
                                         Length(max=128)],
                             render_kw={"maxlength": 128},
                             description='Contraseña')