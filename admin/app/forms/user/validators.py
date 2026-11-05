"""Validadores personalizados de WTForms para el módulo de usuarios."""
from wtforms.validators import ValidationError


def validar_sector_condicional(form, field):
    """Exige sector únicamente cuando el rol seleccionado es Jefe de Servicio."""
    rol_seleccionado = next(
        (
            nombre
            for valor, nombre in form.rol_id.choices
            if valor == form.rol_id.data
        ),
        None,
    )
    if rol_seleccionado == "Jefe de Servicio" and not field.data:
        raise ValidationError("Debe seleccionar un sector para un Jefe de Servicio.")
