"""Formulario de alta y edición de sectores."""
from flask_wtf import FlaskForm
from wtforms import RadioField, SelectMultipleField, StringField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class SectorCreateForm(FlaskForm):
    """Valida la forma de los datos; las reglas de dominio las aplica el service."""

    nombre = StringField(
        "Nombre",
        validators=[
            DataRequired(message="El nombre del sector es obligatorio."),
            Length(max=120, message="El nombre no puede superar 120 caracteres."),
        ],
    )
    descripcion = TextAreaField(
        "Descripción",
        validators=[
            Optional(),
            Length(max=255, message="La descripción no puede superar 255 caracteres."),
        ],
    )
    activo = RadioField(
        "Estado",
        choices=[("true", "Activo"), ("false", "Inactivo")],
        default="true",
        validators=[DataRequired(message="Seleccioná si el sector estará activo o inactivo.")],
    )
    jefes = SelectMultipleField("Jefes de Servicio", coerce=int, validators=[Optional()])