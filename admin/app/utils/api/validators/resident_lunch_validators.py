"""Validación del body de POST /api/resident-lunches."""
from datetime import date

MAX_DIAS = 31


def _es_entero_positivo(valor):
    """Indica si el valor es un entero mayor que cero (``bool`` no cuenta)."""
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def _fecha(valor, campo, errores):
    """Lee una fecha AAAA-MM-DD; agrega un error si el formato no es válido."""
    try:
        return date.fromisoformat(valor)
    except (TypeError, ValueError):
        errores[campo] = "Debe tener formato AAAA-MM-DD."
        return None


def validar_generacion(cuerpo):
    """Valida el body y devuelve ``(datos, errores)``.

    ``datos`` trae ``fecha_inicio``, ``fecha_fin`` (igual a la de inicio si no se
    envía) y ``excluir`` como conjunto de ids. ``errores`` es un dict por campo.
    """
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}

    errores = {}
    inicio = _fecha(cuerpo.get("fecha_inicio"), "fecha_inicio", errores)
    if "fecha_inicio" not in cuerpo:
        errores["fecha_inicio"] = "Es obligatoria."

    fin_crudo = cuerpo.get("fecha_fin")
    fin = inicio
    if fin_crudo is not None:
        fin = _fecha(fin_crudo, "fecha_fin", errores)

    excluir_crudo = cuerpo.get("excluir_person_ids", [])
    if not isinstance(excluir_crudo, list) or not all(
        _es_entero_positivo(x) for x in excluir_crudo
    ):
        errores["excluir_person_ids"] = (
            "Debe ser una lista de ids enteros positivos."
        )
        excluir = set()
    else:
        excluir = set(excluir_crudo)

    if inicio and fin and not errores:
        if fin < inicio:
            errores["fecha_fin"] = "No puede ser anterior a fecha_inicio."
        elif (fin - inicio).days + 1 > MAX_DIAS:
            errores["fecha_fin"] = f"El rango admite hasta {MAX_DIAS} días."

    return {"fecha_inicio": inicio, "fecha_fin": fin, "excluir": excluir}, errores