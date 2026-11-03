"""Validadores de entrada para el módulo de entregas de la API."""
from datetime import datetime

PERSONAS_ENTREGA_MAX = 100


def _entero_positivo(valor):
    """Indica si ``valor`` es un entero positivo (los booleanos no cuentan)."""
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def validar_entrega(cuerpo):
    """Valida el body de ``POST /api/deliveries``.

    Devuelve ``(datos, errores)``. Ignora cualquier fecha, hora o usuario
    que mande el cliente: esos datos los completa el servidor.
    """
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}
    datos, errores = {}, {}

    ids = cuerpo.get("persona_ids")
    if not isinstance(ids, list) or not ids:
        errores["persona_ids"] = "Debe ser una lista con al menos una persona."
    elif len(ids) > PERSONAS_ENTREGA_MAX:
        errores["persona_ids"] = "No puede superar las 100 personas por entrega."
    elif not all(_entero_positivo(i) for i in ids):
        errores["persona_ids"] = "Todos los ids deben ser enteros positivos."
    elif len(set(ids)) != len(ids):
        errores["persona_ids"] = "No puede haber personas repetidas."
    else:
        datos["persona_ids"] = ids

    for campo in ("tipo_comida_id", "tipo_menu_id", "responsable_id"):
        valor = cuerpo.get(campo)
        if _entero_positivo(valor):
            datos[campo] = valor
        else:
            errores[campo] = "Es obligatorio y debe ser un entero positivo."
    return datos, errores


def validar_filtros_entregas(args):
    """Valida los filtros de ``GET /api/deliveries``.

    Devuelve ``(datos, errores)``. Todos los filtros son opcionales.
    """
    datos, errores = {}, {}

    fecha = (args.get("fecha") or "").strip()
    if fecha:
        try:
            datos["fecha"] = datetime.strptime(fecha, "%Y-%m-%d").date()
        except ValueError:
            errores["fecha"] = "Formato inválido, usar AAAA-MM-DD."

    for campo in ("sector_id", "tipo_comida_id"):
        valor = (args.get(campo) or "").strip()
        if valor:
            if not (valor.isascii() and valor.isdigit()):
                errores[campo] = "Debe ser un número entero."
            else:
                datos[campo] = int(valor)
    return datos, errores
