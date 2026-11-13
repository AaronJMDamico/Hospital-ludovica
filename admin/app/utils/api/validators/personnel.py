"""Validación de filtros para la API de personal."""

from app.forms.staff.validators import validate_staff_data

ESTADOS = ("activo", "inactivo", "todos")


def _entero_positivo(valor, campo, errores):
    """Valida que el valor es positivo."""
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        errores[campo] = "Debe ser un entero positivo."
        return None
    if numero <= 0:
        errores[campo] = "Debe ser un entero positivo."
        return None
    return numero


def validar_filtros_personal(args):
    """Valida y normaliza los filtros del listado de personal."""
    filtros = {
        "dni": args.get("dni", "").strip(),
        "nombre": args.get("nombre", "").strip(),
        "apellido": args.get("apellido", "").strip(),
        "q": args.get("q", "").strip(),
        "sector": None,
        "tipo_personal": None,
        "estado": args.get("estado", "activo").strip().lower(),
        "pagina": 1,
        "por_pagina": None,
    }
    errores = {}

    if args.get("sector") is not None:
        filtros["sector"] = _entero_positivo(args.get("sector"), "sector", errores)

    if args.get("tipo_personal") is not None:
        tipo = args.get("tipo_personal", "").strip()
        if tipo.isdecimal():
            filtros["tipo_personal"] = int(tipo)
            if filtros["tipo_personal"] <= 0:
                errores["tipo_personal"] = "Debe ser un entero positivo."
        elif not tipo:
            errores["tipo_personal"] = "No puede estar vacío."
        else:
            filtros["tipo_personal"] = tipo

    if filtros["estado"] not in ESTADOS:
        errores["estado"] = "Debe ser activo, inactivo o todos."

    if args.get("page") is not None:
        filtros["pagina"] = _entero_positivo(args.get("page"), "page", errores)
    if args.get("pagina") is not None:
        filtros["pagina"] = _entero_positivo(args.get("pagina"), "pagina", errores)

    if args.get("per_page") is not None:
        filtros["por_pagina"] = _entero_positivo(
            args.get("per_page"), "per_page", errores
        )
        if filtros["por_pagina"] is not None and filtros["por_pagina"] > 25:
            errores["per_page"] = "No puede superar 25 registros por página."

    return filtros, errores


def validar_personal(cuerpo):
    """Valida el formato del cuerpo de alta o modificación de personal."""
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}
    return validate_staff_data(cuerpo)
