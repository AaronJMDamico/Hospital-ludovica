"""Validación de bodies y filtros para los pedidos nominados."""
from datetime import date

COMIDAS = ("Desayuno", "Almuerzo", "Merienda", "Cena")
ESTADOS = ("Confirmado", "Autorizado", "Rechazado")
MAX_DIAS_RANGO = 31
MAX_ITEMS = 2000


def _fecha_iso(valor):
    """Devuelve una fecha ISO estricta o None si el valor no es válido."""
    if not isinstance(valor, str):
        return None
    try:
        fecha = date.fromisoformat(valor)
    except ValueError:
        return None
    return fecha if fecha.isoformat() == valor else None


def _canonizar_opcion(valor, opciones):
    """Normaliza espacios y mayúsculas contra una lista de valores válidos."""
    if not isinstance(valor, str):
        return None
    buscado = valor.strip().casefold()
    return next((opcion for opcion in opciones if opcion.casefold() == buscado), None)


def _validar_items(items):
    """Valida personas y comidas sin aceptar datos que el servidor calcula."""
    errores = {}
    normalizados = []
    vistos = set()
    if not isinstance(items, list) or not items:
        return [], {"items": "Debe incluir al menos una persona y comida."}
    if len(items) > MAX_ITEMS:
        return [], {"items": f"No se pueden incluir más de {MAX_ITEMS} solicitudes."}

    for indice, item in enumerate(items):
        clave = f"items[{indice}]"
        if not isinstance(item, dict):
            errores[clave] = "Cada solicitud debe ser un objeto."
            continue
        if set(item) != {"persona_id", "tipo_comida"}:
            errores[clave] = (
                "Cada solicitud solo puede incluir persona_id y tipo_comida."
            )
            continue

        persona_id = item.get("persona_id")
        if (
            isinstance(persona_id, bool)
            or not isinstance(persona_id, int)
            or persona_id <= 0
        ):
            errores[f"{clave}.persona_id"] = (
                "La persona es obligatoria y debe ser un entero positivo."
            )
            continue

        comida = _canonizar_opcion(item.get("tipo_comida"), COMIDAS)
        if comida is None:
            errores[f"{clave}.tipo_comida"] = (
                "La comida debe ser Desayuno, Almuerzo, Merienda o Cena."
            )
            continue

        combinacion = (persona_id, comida)
        if combinacion in vistos:
            errores[clave] = (
                "La persona no puede repetirse para el mismo tipo de comida."
            )
            continue
        vistos.add(combinacion)
        normalizados.append(
            {"persona_id": persona_id, "tipo_comida": comida}
        )
    return normalizados, errores


def validar_creacion_pedidos(cuerpo):
    """Valida fechas e ítems; el sector y el menú nunca vienen del cliente."""
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}
    errores = {}
    permitidos = {"fecha_inicio", "fecha_fin", "items"}
    if "sector_id" in cuerpo:
        errores["sector_id"] = "El sector se obtiene del usuario autenticado."
    campos_desconocidos = set(cuerpo) - permitidos
    if campos_desconocidos:
        errores["cuerpo"] = (
            "El cuerpo contiene campos no permitidos: "
            + ", ".join(sorted(campos_desconocidos))
            + "."
        )

    inicio = _fecha_iso(cuerpo.get("fecha_inicio"))
    fin = _fecha_iso(cuerpo.get("fecha_fin"))
    if inicio is None:
        errores["fecha_inicio"] = "Debe ser una fecha válida con formato AAAA-MM-DD."
    if fin is None:
        errores["fecha_fin"] = "Debe ser una fecha válida con formato AAAA-MM-DD."
    if inicio is not None and fin is not None:
        if fin < inicio:
            errores["fecha_fin"] = "No puede ser anterior a fecha_inicio."
        elif (fin - inicio).days + 1 > MAX_DIAS_RANGO:
            errores["fecha_fin"] = (
                f"El rango no puede superar {MAX_DIAS_RANGO} días."
            )

    items, errores_items = _validar_items(cuerpo.get("items"))
    errores.update(errores_items)
    return {
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "items": items,
    }, errores


def validar_actualizacion_pedido(cuerpo):
    """Valida los ítems que reemplazan el detalle de un pedido diario."""
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}
    errores = {}
    if "sector_id" in cuerpo:
        errores["sector_id"] = "El sector se obtiene del usuario autenticado."
    campos_desconocidos = set(cuerpo) - {"items"}
    if campos_desconocidos:
        errores["cuerpo"] = (
            "El cuerpo contiene campos no permitidos: "
            + ", ".join(sorted(campos_desconocidos))
            + "."
        )
    items, errores_items = _validar_items(cuerpo.get("items"))
    errores.update(errores_items)
    return {"items": items}, errores


def validar_filtros_pedidos(args):
    """Valida los filtros opcionales del listado de pedidos."""
    filtros = {
        "fecha_inicio": None,
        "fecha_fin": None,
        "tipo_comida": None,
        "estado": None,
    }
    errores = {}
    for campo in ("fecha_inicio", "fecha_fin"):
        valor = args.get(campo)
        if valor is not None and valor.strip():
            fecha = _fecha_iso(valor)
            if fecha is None:
                errores[campo] = (
                    "Debe ser una fecha válida con formato AAAA-MM-DD."
                )
            else:
                filtros[campo] = fecha

    inicio, fin = filtros["fecha_inicio"], filtros["fecha_fin"]
    if inicio is not None and fin is not None and fin < inicio:
        errores["fecha_fin"] = "No puede ser anterior a fecha_inicio."

    tipo_comida = args.get("tipo_comida")
    if tipo_comida is not None and tipo_comida.strip():
        comida = _canonizar_opcion(tipo_comida, COMIDAS)
        if comida is None:
            errores["tipo_comida"] = (
                "La comida debe ser Desayuno, Almuerzo, Merienda o Cena."
            )
        else:
            filtros["tipo_comida"] = comida

    estado_parametro = args.get("estado")
    if estado_parametro is not None and estado_parametro.strip():
        estado = _canonizar_opcion(estado_parametro, ESTADOS)
        if estado is None:
            errores["estado"] = (
                "El estado debe ser Confirmado, Autorizado o Rechazado."
            )
        else:
            filtros["estado"] = estado
    return filtros, errores
