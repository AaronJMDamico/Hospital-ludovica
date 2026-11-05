"""Formulario para el alta y edición de tipos de personal."""
from flask_wtf import FlaskForm
from wtforms import StringField, BooleanField
from wtforms.validators import DataRequired, Length

MAX_NOMBRE = 50


class StaffTypeForm(FlaskForm):
    """Alta y edición de un tipo de personal."""

    nombre = StringField(
        "Nombre",
        validators=[
            DataRequired("Este campo es obligatorio"),
            Length(max=MAX_NOMBRE),
        ],
        description="Ejemplos: Residente, Personal Fijo",
    )

    requiere_sector = BooleanField(
        "Requiere sector",
        description="Si se activa, el personal de este tipo debe tener sector",
    )
