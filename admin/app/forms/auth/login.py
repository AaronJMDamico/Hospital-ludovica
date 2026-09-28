from flask_wtf import FlaskForm
from wtforms import PasswordField, EmailField
from wtforms.validators import DataRequired, Email

class LoginForm (FlaskForm):
    Email = EmailField('Email',
                       validators=[DataRequired("Este campo es obligatorio"), Email ("El campo debe ser un correo electrónico válido")],
                       description="Ingrese su correo electrónico")
    
    Password = PasswordField('Contraseña',
                             validators=[DataRequired("Este campo es obligatorio")],
                             description="Ingrese su contraseña")