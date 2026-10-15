"""Validación de los filtros de búsqueda del listado de personal.

Recibe los parámetros de la URL (``request.args``) y devuelve los filtros
ya normalizados; los valores inválidos se reemplazan por su valor por
defecto y se informan en el diccionario de errores.
"""
import re

from app.forms.staff.validators import clean_text

ESTADOS = ("activo", "inactivo", "todos")
ORDENES = ("apellido", "dni", "fecha")
SENTIDOS = ("asc", "desc")
DNI_PARCIAL_REGEX = re.compile(r"^\d{1,8}$", re.ASCII)
BUSQUEDA_MAX = 80
MAX_ID = 2_147_483_647
MAX_PAGINA = 1_000_000


def _parse_positive_int(raw, maximum):
    """Convierte ``raw`` en entero positivo acotado, o devuelve ``None``."""
    if raw.isascii() and raw.isdigit() and 0 < int(raw) <= maximum:
        return int(raw)
    return None


def validate_staff_filters(args):
    """Valida y normaliza los filtros del listado de personal.

    Args:
        args (Mapping): parámetros de consulta (``dni``, ``q``,
            ``sector_id``, ``tipo_personal_id``, ``estado``, ``sort``,
            ``dir`` y ``page``).

    Returns:
        tuple[dict, dict]: ``(filters, errors)``. ``filters`` siempre trae
        todas las claves con valores utilizables; ``errors`` mapea el
        campo inválido con su mensaje.
    """
    filters = {
        "dni": "",
        "q": "",
        "sector_id": None,
        "tipo_personal_id": None,
        "estado": "activo",
        "sort": "apellido",
        "dir": "asc",
        "page": 1,
    }
    errors = {}

    dni = clean_text(args.get("dni")).replace(".", "")
    if dni:
        if DNI_PARCIAL_REGEX.match(dni):
            filters["dni"] = dni
        else:
            errors["dni"] = "El DNI debe contener solo números (hasta 8 dígitos)."

    q = clean_text(args.get("q"))
    if len(q) > BUSQUEDA_MAX:
        errors["q"] = f"La búsqueda no puede superar los {BUSQUEDA_MAX} caracteres."
    else:
        filters["q"] = q

    for field, label in (("sector_id", "sector"), ("tipo_personal_id", "tipo de personal")):
        raw = clean_text(args.get(field))
        if raw:
            value = _parse_positive_int(raw, MAX_ID)
            if value is None:
                errors[field] = f"El {label} indicado no es válido."
            else:
                filters[field] = value

    opciones = (
        ("estado", ESTADOS, "estado"),
        ("sort", ORDENES, "criterio de orden"),
        ("dir", SENTIDOS, "sentido de orden"),
    )
    for field, validos, label in opciones:
        raw = clean_text(args.get(field)).lower()
        if raw:
            if raw in validos:
                filters[field] = raw
            else:
                errors[field] = f"El {label} indicado no es válido."

    page = _parse_positive_int(clean_text(args.get("page")), MAX_PAGINA)
    if page is not None:
        filters["page"] = page

    return filters, errors
