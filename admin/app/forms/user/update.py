from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, EmailField, SelectField
from wtforms.validators import DataRequired, Length, Email, EqualTo, Optional, Regexp


class UserUpdateForm(FlaskForm):
    email = EmailField('Email',
                        validators=[DataRequired("Este campo es obligatorio"), Email("El campo debe ser un correo electrónico"), Length(max=120, message="No debe exceder %(max)d caracteres")],
                        description='ejemplo@correo.com')

    nombre = StringField('Nombre',
                           validators=[DataRequired("Este campo es obligatorio"), Length(min=2, max=80, message="Debe tener entre %(min)d y %(max)d caracteres")],
                           description='Juan')

    apellido = StringField('Apellido',
                           validators=[DataRequired("Este campo es obligatorio"), Length(min=2, max=80, message="Debe tener entre %(min)d y %(max)d caracteres")],
                           description='Gomez')

    dni = StringField('DNI',
                      validators=[DataRequired("Este campo es obligatorio"), Regexp(r"^\d{7,10}$", message="Solo números (7 a 10 dígitos)")])

    rol_id = SelectField('Rol',
                           choices=[], coerce=int,
                           validators=[DataRequired("Debe seleccionar un rol")])

    sector_id = SelectField('Sector',
                           choices=[], coerce=int,
                           validators=[DataRequired("Debe seleccionar un sector")])

    password = PasswordField('Nueva Contraseña (opcional)',
                             validators=[Optional(), Length(min=8, max=128, message="Debe tener entre %(min)d y %(max)d caracteres")],
                             description='Dejar vacío para mantener la contraseña actual')

    confirm_password = PasswordField('Confirmar Nueva Contraseña',
                             validators=[EqualTo('password', message='Las contraseñas deben coincidir')],
                             description='Confirmar nueva contraseña si se cambió')