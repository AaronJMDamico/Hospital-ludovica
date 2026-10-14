from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange

from app.services.settings.configuration import MAX_ITEMS_POR_PAGINA, MAX_MENSAJE


class SettingsForm(FlaskForm):
    """Formulario de parámetros generales del sistema.

    Es solo la primera capa de validación (feedback inmediato en la
    interfaz). La regla real vive en ``app.services.settings``: rangos,
    obligatoriedad y permiso se vuelven a verificar al guardar.
    """

    items_por_pagina = IntegerField(
        "Elementos por página",
        validators=[
            DataRequired("Este campo es obligatorio"),
            NumberRange(
                min=1,
                max=MAX_ITEMS_POR_PAGINA,
                message=f"Debe estar entre 1 y {MAX_ITEMS_POR_PAGINA}",
            ),
        ],
        description="Cantidad de registros por página en los listados",
    )

    sitio_en_mantenimiento = BooleanField(
        "Sitio en mantenimiento",
        description="Si se activa, solo el Administrador puede navegar",
    )

    mensaje_mantenimiento = TextAreaField(
        "Mensaje de mantenimiento",
        validators=[
            DataRequired("Este campo es obligatorio"),
            Length(
                max=MAX_MENSAJE,
                message=f"No puede superar los {MAX_MENSAJE} caracteres",
            ),
        ],
        description="Texto que ven los usuarios durante el mantenimiento",
    )
