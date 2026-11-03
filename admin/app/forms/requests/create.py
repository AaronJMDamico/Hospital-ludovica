"""Formulario de alta de pedidos nominados."""
from datetime import date

from flask_wtf import FlaskForm
from wtforms import DateField, FieldList, Form, FormField, IntegerField, SelectField
from wtforms.validators import DataRequired, InputRequired, NumberRange, ValidationError

from app.utils.api.validators.requests import COMIDAS, MAX_ITEMS, PERIODICIDADES


class ItemPedidoForm(Form):
    """Un renglón persona/comida del pedido."""

    persona_id = IntegerField(
        "Persona",
        validators=[
            InputRequired(message="Seleccioná una persona."),
            NumberRange(min=1, message="La persona no es válida."),
        ],
    )
    tipo_comida = SelectField(
        "Comida",
        choices=[(comida, comida) for comida in COMIDAS],
        validators=[DataRequired(message="Seleccioná una comida.")],
    )


class PedidoForm(FlaskForm):
    """Valida la forma de los datos; las reglas de dominio las aplica el service."""

    periodicidad = SelectField(
        "Periodicidad",
        choices=[(p, p.capitalize()) for p in PERIODICIDADES],
        default="diaria",
        validators=[DataRequired(message="La periodicidad es obligatoria.")],
    )
    fecha_inicio = DateField(
        "Fecha de inicio",
        default=date.today,
        validators=[DataRequired(message="La fecha de inicio es obligatoria.")],
    )
    fecha_fin = DateField(
        "Fecha de fin",
        default=date.today,
        validators=[DataRequired(message="La fecha de fin es obligatoria.")],
    )
    items = FieldList(FormField(ItemPedidoForm), min_entries=1, max_entries=MAX_ITEMS)

    def validate_items(self, field):
        """Verifica que no se repita la misma persona y tipo de comida."""
        vistos = set()
        for item in field:
            clave = (item.persona_id.data, item.tipo_comida.data)
            if clave in vistos:
                raise ValidationError(
                    "La persona no puede repetirse para el mismo tipo de comida."
                )
            vistos.add(clave)

    def items_data(self):
        """Ítems en el formato que espera el service."""
        return [
            {"persona_id": i.persona_id.data, "tipo_comida": i.tipo_comida.data}
            for i in self.items
        ]