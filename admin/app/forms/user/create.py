"""Formulario WTForms para el alta de usuarios."""
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, EmailField, SelectField
from wtforms.validators import DataRequired, InputRequired, Length, Email, EqualTo, Regexp

from app.forms.user.validators import validar_sector_condicional


class UserCreateForm(FlaskForm):
    """Formulario para el alta de un nuevo usuario."""
    email = EmailField('Email',
                        validators=[DataRequired("Este campo es obligatorio"), Email("El campo debe ser un correo electrónico"), Length(max=120, message="No debe exceder %(max)d caracteres")],
                        render_kw={"maxlength": 120},
                        description='ejemplo@correo.com')

    nombre = StringField('Nombre',
                           validators=[
                               DataRequired("Este campo es obligatorio"),
                               Length(min=2, max=80, message="Debe tener entre %(min)d y %(max)d caracteres"),
                               Regexp(
                                   r"^[^\W\d_][^\W\d_\u0300-\u036f]*(?:[ '\u2019-][^\W\d_][^\W\d_\u0300-\u036f]*)*$",
                                   message="Use solo letras, espacios, apóstrofes o guiones.",
                               ),
                           ],
                           render_kw={
                               "minlength": 2,
                               "maxlength": 80,
                               "pattern": r"[\p{L}\p{M}]+(?:[ '\u2019-][\p{L}\p{M}]+)*",
                           },
                           description='Juan')

    apellido = StringField('Apellido',
                           validators=[
                               DataRequired("Este campo es obligatorio"),
                               Length(min=2, max=80, message="Debe tener entre %(min)d y %(max)d caracteres"),
                               Regexp(
                                   r"^[^\W\d_][^\W\d_\u0300-\u036f]*(?:[ '\u2019-][^\W\d_][^\W\d_\u0300-\u036f]*)*$",
                                   message="Use solo letras, espacios, apóstrofes o guiones.",
                               ),
                           ],
                           render_kw={
                               "minlength": 2,
                               "maxlength": 80,
                               "pattern": r"[\p{L}\p{M}]+(?:[ '\u2019-][\p{L}\p{M}]+)*",
                           },
                           description='Gomez')

    dni = StringField('DNI',
                      validators=[DataRequired("Este campo es obligatorio"), Regexp(r"^\d{7,10}$", message="Solo números (7 a 10 dígitos)")],
                      description='12345678',
                      render_kw={"pattern": "[0-9]{7,10}", "inputmode": "numeric", "maxlength": 10})

    rol_id = SelectField('Rol',
                           choices=[], coerce=int,
                           validators=[DataRequired("Debe seleccionar un rol")])

    sector_id = SelectField('Sector',
                           choices=[], coerce=int, default=0,
                           validators=[validar_sector_condicional])

    activo = SelectField('Estado',
                         choices=[(1, 'Activo'), (0, 'Inactivo')],
                         coerce=int,
                         default=1,
                         validators=[InputRequired("Debe seleccionar un estado")])

    password = PasswordField('Contraseña',
                             validators=[DataRequired("Este campo es obligatorio"), Length(min=8, max=128, message="Debe tener entre %(min)d y %(max)d caracteres")],
                             render_kw={"minlength": 8, "maxlength": 128},
                             description='Ingresa la contraseña (mínimo 8 caracteres)')

    confirm_password = PasswordField('Confirmar Contraseña',
                             validators=[
                                 DataRequired("Debes confirmar la contraseña."),
                                 EqualTo('password', message='Las contraseñas deben coincidir'),
                             ],
                             render_kw={"maxlength": 128},
                                     description='Repita la contraseña')