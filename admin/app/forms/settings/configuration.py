"""Formulario de lectura y edición de los parámetros generales del sistema."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, TimeField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange

from app.services.settings.configuration import MAX_ITEMS_POR_PAGINA, MAX_MENSAJE


class SettingsForm(FlaskForm):
    """Formulario de parámetros generales del sistema.

    Es solo la primera capa de validación (feedback inmediato en la
    interfaz). La regla real vive en ``app.services.settings.configuration``:
    rangos, horarios, obligatoriedad y permiso se verifican al guardar.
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
        render_kw={"rows": 3},
        description="Texto que ven los usuarios durante el mantenimiento",
    )

    horario_desayuno_inicio = TimeField(
        "Inicio del desayuno",
        format="%H:%M",
        validators=[DataRequired("Este campo es obligatorio")],
        render_kw={"required": True, "aria-describedby": "error-horario_desayuno_fin"},
    )
    horario_desayuno_fin = TimeField(
        "Fin del desayuno",
        format="%H:%M",
        validators=[DataRequired("Este campo es obligatorio")],
        render_kw={"required": True, "aria-describedby": "error-horario_desayuno_fin"},
    )
    horario_almuerzo_inicio = TimeField(
        "Inicio del almuerzo",
        format="%H:%M",
        validators=[DataRequired("Este campo es obligatorio")],
        render_kw={"required": True, "aria-describedby": "error-horario_almuerzo_fin"},
    )
    horario_almuerzo_fin = TimeField(
        "Fin del almuerzo",
        format="%H:%M",
        validators=[DataRequired("Este campo es obligatorio")],
        render_kw={"required": True, "aria-describedby": "error-horario_almuerzo_fin"},
    )
    horario_merienda_inicio = TimeField(
        "Inicio de la merienda",
        format="%H:%M",
        validators=[DataRequired("Este campo es obligatorio")],
        render_kw={"required": True, "aria-describedby": "error-horario_merienda_fin"},
    )
    horario_merienda_fin = TimeField(
        "Fin de la merienda",
        format="%H:%M",
        validators=[DataRequired("Este campo es obligatorio")],
        render_kw={"required": True, "aria-describedby": "error-horario_merienda_fin"},
    )
    horario_cena_inicio = TimeField(
        "Inicio de la cena",
        format="%H:%M",
        validators=[DataRequired("Este campo es obligatorio")],
        render_kw={"required": True, "aria-describedby": "error-horario_cena_fin"},
    )
    horario_cena_fin = TimeField(
        "Fin de la cena",
        format="%H:%M",
        validators=[DataRequired("Este campo es obligatorio")],
        render_kw={"required": True, "aria-describedby": "error-horario_cena_fin"},
    )
    horario_corte = TimeField(
        "Horario de corte",
        format="%H:%M",
        validators=[DataRequired("Este campo es obligatorio")],
        render_kw={"required": True},
        description="Hora límite del día anterior a la fecha del pedido",
    )
