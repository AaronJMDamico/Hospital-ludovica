"""Validaciones del lado del servidor para el alta de personal.

Este módulo es puro: recibe un diccionario con los datos crudos del
formulario (o de una fila de CSV) y devuelve el resultado de validar el
*formato* de cada campo. No consulta la base de datos; las reglas que
dependen de ella (unicidad del DNI, existencia del tipo de personal,
sector activo, etc.) se aplican en ``app.services.staff_service``.
"""
import re

DNI_REGEX = re.compile(r"^\d{7,8}$", re.ASCII)
# Letras (con tildes, ñ, ü), separadas por un espacio, apóstrofe o guion.
NOMBRE_REGEX = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$")
NOMBRE_MIN = 2
NOMBRE_MAX = 80


def clean_text(value):
    """Quita espacios sobrantes y colapsa los espacios internos.

    Args:
        value: valor crudo; puede ser ``None``.

    Returns:
        str: texto normalizado ("" si el valor es ``None``).
    """
    return " ".join(str(value if value is not None else "").split())


def _validate_name(raw, label):
    """Valida un nombre o apellido; devuelve ``(valor, error)``."""
    value = clean_text(raw)
    if not value:
        return None, f"El {label} es obligatorio."
    if not NOMBRE_MIN <= len(value) <= NOMBRE_MAX:
        return None, (
            f"El {label} debe tener entre {NOMBRE_MIN} y {NOMBRE_MAX} caracteres."
        )
    if not NOMBRE_REGEX.match(value):
        return None, f"El {label} solo puede contener letras, espacios, guiones y apóstrofes."
    return value, None


def validate_staff_data(data):
    """Valida el formato de los datos de una persona del personal.

    Args:
        data (Mapping): datos crudos con las claves ``dni``, ``nombre``,
            ``apellido``, ``tipo_personal_id``, ``tipo_menu_id`` y
            ``sector_id`` (opcional).

    Returns:
        tuple[dict, dict]: ``(cleaned, errors)``. ``cleaned`` contiene los
        campos válidos ya normalizados (``sector_id`` es ``None`` si no se
        envió); ``errors`` mapea el nombre del campo con su mensaje.
    """
    cleaned, errors = {}, {}

    dni = clean_text(data.get("dni")).replace(".", "")
    if not dni:
        errors["dni"] = "El DNI es obligatorio."
    elif not DNI_REGEX.match(dni):
        errors["dni"] = "El DNI debe contener solo números (7 u 8 dígitos)."
    else:
        cleaned["dni"] = dni

    for field, label in (("nombre", "nombre"), ("apellido", "apellido")):
        value, error = _validate_name(data.get(field), label)
        if error:
            errors[field] = error
        else:
            cleaned[field] = value

    campos_fk = (
        ("tipo_personal_id", "tipo de personal", True),
        ("tipo_menu_id", "tipo de menú", True),
        ("sector_id", "sector", False),
    )
    for field, label, required in campos_fk:
        raw = clean_text(data.get(field))
        if not raw:
            if required:
                errors[field] = f"Debe seleccionar el {label}."
            else:
                cleaned[field] = None
        elif not (raw.isascii() and raw.isdigit()) or int(raw) <= 0:
            errors[field] = f"El {label} seleccionado no es válido."
        else:
            cleaned[field] = int(raw)

    return cleaned, errors
