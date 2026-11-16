"""Formulario WTForms para la edición de usuarios."""
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, EmailField, SelectField
from wtforms.validators import DataRequired, InputRequired, Length, Email, EqualTo, Optional, Regexp

from app.forms.user.validators import validar_sector_condicional


class UserUpdateForm(FlaskForm):
    """Formulario para la edición de un usuario existente."""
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
                         validators=[InputRequired("Debe seleccionar un estado")])

    password = PasswordField('Nueva Contraseña (opcional)',
                             validators=[Optional(), Length(min=8, max=128, message="Debe tener entre %(min)d y %(max)d caracteres")],
                             render_kw={"minlength": 8, "maxlength": 128},
                             description='Dejar vacío para mantener la contraseña actual')

    confirm_password = PasswordField('Confirmar Nueva Contraseña',
                             validators=[EqualTo('password', message='Las contraseñas deben coincidir')],
                             render_kw={"maxlength": 128},
                             description='Confirmar nueva contraseña si se cambió')