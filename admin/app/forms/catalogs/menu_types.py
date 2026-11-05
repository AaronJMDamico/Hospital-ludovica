"""Formulario para el alta y edición de tipos de menú."""
from flask_wtf import FlaskForm
from wtforms import StringField
from wtforms.validators import DataRequired, Length

MAX_NOMBRE = 50


class MenuTypeForm(FlaskForm):
    """Alta y edición de un tipo de menú. Primera capa; la regla real
    vive en ``app.services.catalogs``."""

    nombre = StringField(
        "Nombre",
        validators=[
            DataRequired("Este campo es obligatorio"),
            Length(max=MAX_NOMBRE),
        ],
        description="Ejemplos: General, Vegetariano, Celiaco",
    )