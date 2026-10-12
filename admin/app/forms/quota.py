"""Formulario web para crear y actualizar cupos."""
from flask_wtf import FlaskForm
from wtforms import IntegerField, SelectField
from wtforms.validators import DataRequired, NumberRange


class QuotaForm(FlaskForm):
    sector_id = SelectField(
        "Sector",
        coerce=int,
        validators=[DataRequired("Seleccioná un sector.")],
    )
    tipo_comida_id = SelectField(
        "Tipo de comida",
        coerce=int,
        validators=[DataRequired("Seleccioná un tipo de comida.")],
    )
    cantidad = IntegerField(
        "Cantidad máxima",
        validators=[
            DataRequired("Ingresá una cantidad."),
            NumberRange(min=1, message="La cantidad debe ser mayor que cero."),
        ],
    )
