"""Validación del lado del servidor para los endpoints de cupos."""

COMIDAS = ("Desayuno", "Almuerzo", "Merienda", "Cena")


def _canonizar_comida(valor):
    """Devuelve el nombre canónico de la comida o None si no coincide."""
    if not isinstance(valor, str):
        return None
    normalizado = valor.strip().lower()
    for nombre in COMIDAS:
        if nombre.lower() == normalizado:
            return nombre
    return None


def validar_filtros_cupos(args):
    """Valida los query params opcionales del listado de cupos.

    Recibe los argumentos del request y devuelve ``(filtros, errores)``:
    ``filtros`` trae sector (entero o None) y comida (nombre canónico o
    None), y ``errores`` un dict por campo (vacío si todo está bien).
    """
    filtros = {"sector": None, "comida": None}
    errores = {}
    if args.get("sector") is not None:
        try:
            filtros["sector"] = int(args.get("sector"))
        except (TypeError, ValueError):
            errores["sector"] = "El sector debe ser un entero."
    if args.get("comida") is not None:
        comida = _canonizar_comida(args.get("comida"))
        if comida is None:
            errores["comida"] = "La comida debe ser Desayuno, Almuerzo, Merienda o Cena."
        else:
            filtros["comida"] = comida
    return filtros, errores
