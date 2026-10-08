from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, EmailField, SelectField
from wtforms.validators import DataRequired, Length, Email, EqualTo, Regexp


class UserCreateForm(FlaskForm):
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
                      validators=[DataRequired("Este campo es obligatorio"), Regexp(r"^\d{7,10}$", message="Solo números (7 a 10 dígitos)")],
                      description='12345678',
                      render_kw={"pattern": "[0-9]{7,10}", "inputmode": "numeric"})

    rol_id = SelectField('Rol',
                           choices=[], coerce=int,
                           validators=[DataRequired("Debe seleccionar un rol")])

    sector_id = SelectField('Sector',
                           choices=[], coerce=int,
                           validators=[DataRequired("Debe seleccionar un sector")])

    password = PasswordField('Contraseña',
                             validators=[DataRequired("Este campo es obligatorio"), Length(min=8, max=128, message="Debe tener entre %(min)d y %(max)d caracteres")],
                             description='Ingresa la contraseña (mínimo 8 caracteres)')

    confirm_password = PasswordField('Confirmar Contraseña',
                             validators=[DataRequired(), EqualTo('password', message='Las contraseñas deben coincidir')],
                                     description='Repita la contraseña')