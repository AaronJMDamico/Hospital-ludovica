"""Validaciones del body para la generación de almuerzos de residentes."""
from datetime import date

MAX_DIAS_RANGO = 31


def _fecha_iso(valor):
    """Convierte una fecha ISO estricta o devuelve ``None`` si no es válida."""
    if not isinstance(valor, str):
        return None
    try:
        fecha = date.fromisoformat(valor)
    except ValueError:
        return None
    return fecha if fecha.isoformat() == valor else None


def validar_generacion_almuerzos(cuerpo):
    """Valida fechas y exclusiones del pedido de generación.

    Args:
        cuerpo: Objeto JSON recibido por el endpoint.

    Returns:
        Tupla con los datos normalizados y errores indexados por campo.
    """
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}

    errores = {}
    permitidos = {"fecha", "fecha_inicio", "fecha_fin", "excluir_persona_ids"}
    desconocidos = set(cuerpo) - permitidos
    if desconocidos:
        errores["cuerpo"] = (
            "El cuerpo contiene campos no permitidos: "
            + ", ".join(sorted(desconocidos))
            + "."
        )

    if cuerpo.get("fecha") is not None:
        if "fecha_inicio" in cuerpo or "fecha_fin" in cuerpo:
            errores["fecha"] = "Usá fecha o el rango, no ambos formatos."
        inicio = fin = _fecha_iso(cuerpo.get("fecha"))
        if inicio is None:
            errores["fecha"] = "Debe tener formato AAAA-MM-DD y ser una fecha válida."
    else:
        inicio = _fecha_iso(cuerpo.get("fecha_inicio"))
        fin = _fecha_iso(cuerpo.get("fecha_fin"))
        if inicio is None:
            errores["fecha_inicio"] = "Debe tener formato AAAA-MM-DD y ser una fecha válida."
        if fin is None:
            errores["fecha_fin"] = "Debe tener formato AAAA-MM-DD y ser una fecha válida."
        if inicio is not None and fin is not None:
            if fin < inicio:
                errores["fecha_fin"] = "No puede ser anterior a fecha_inicio."
            elif (fin - inicio).days + 1 > MAX_DIAS_RANGO:
                errores["fecha_fin"] = (
                    f"El rango no puede superar {MAX_DIAS_RANGO} días."
                )

    exclusiones = cuerpo.get("excluir_persona_ids", [])
    if not isinstance(exclusiones, list):
        errores["excluir_persona_ids"] = "Debe ser una lista de ids de personas."
        exclusiones = []
    elif any(
        isinstance(persona_id, bool)
        or not isinstance(persona_id, int)
        or persona_id <= 0
        for persona_id in exclusiones
    ):
        errores["excluir_persona_ids"] = "Cada id debe ser un entero positivo."
    elif len(exclusiones) != len(set(exclusiones)):
        errores["excluir_persona_ids"] = "No se pueden repetir ids de personas."

    return {
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "excluir_persona_ids": set(exclusiones)
        if not errores.get("excluir_persona_ids") else set(),
    }, errores
