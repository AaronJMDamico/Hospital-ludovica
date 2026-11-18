"""Validaciones del lado del servidor para la autorización de pedidos.

Reciben los datos crudos del request y devuelven el resultado de la
validación, sin tocar la base ni Flask.
"""
from datetime import date, datetime, timezone

ESTADOS_FILTRO = {
    "confirmado": "Confirmado", "autorizado": "Autorizado", "rechazado": "Rechazado",
}
# Valores canónicos (sin tilde) del filtro de condición. Omitir el parámetro
# equivale a "todas", tal como pide la consigna para los filtros.
CONDICIONES_FILTRO = {"regular": "Regular", "excepcion": "Excepcion"}
AGRUPACIONES = ("fecha",)
MAX_MOTIVO = 255
POR_PAGINA_MAXIMO = 25


def _es_entero(valor):
    """Indica si el valor es un entero real (``bool`` no cuenta)."""
    return isinstance(valor, int) and not isinstance(valor, bool)


def validar_decisiones(solicitudes):
    """Valida la forma de la lista de decisiones del PUT.

    Cada elemento debe ser ``{"detalle_id": int, "autorizada": bool}``
    y no puede repetirse el ``detalle_id``. Devuelve
    ``(decisiones, errores)``: ``decisiones`` es un dict
    ``{detalle_id: autorizada}`` y ``errores`` una lista de mensajes.
    """
    if not isinstance(solicitudes, list) or not solicitudes:
        return {}, ["'solicitudes' debe ser una lista no vacía."]
    decisiones = {}
    errores = []
    for posicion, item in enumerate(solicitudes):
        if not isinstance(item, dict):
            errores.append(f"solicitudes[{posicion}] debe ser un objeto.")
            continue
        detalle_id = item.get("detalle_id")
        autorizada = item.get("autorizada")
        if not _es_entero(detalle_id) or detalle_id <= 0:
            errores.append(
                f"solicitudes[{posicion}].detalle_id debe ser un entero positivo."
            )
            continue
        if not isinstance(autorizada, bool):
            errores.append(
                f"solicitudes[{posicion}].autorizada debe ser true o false."
            )
            continue
        if detalle_id in decisiones:
            errores.append(f"El detalle_id {detalle_id} está repetido.")
            continue
        decisiones[detalle_id] = autorizada
    return decisiones, errores


def validar_motivo(motivo):
    """Valida el motivo de rechazo (opcional).

    Devuelve ``(motivo_limpio, error)``. Un motivo ausente o vacío se
    guarda como ``None``.
    """
    if motivo is None:
        return None, None
    if not isinstance(motivo, str):
        return None, "El motivo debe ser texto."
    motivo = motivo.strip()
    if not motivo:
        return None, None
    if len(motivo) > MAX_MOTIVO:
        return None, f"El motivo no puede superar los {MAX_MOTIVO} caracteres."
    return motivo, None


def _entero_positivo(args, nombre, errores):
    """Lee un entero positivo opcional de la query; agrega un error si es inválido."""
    texto = args.get(nombre)
    if texto is None or texto == "":
        return None
    try:
        valor = int(texto)
    except ValueError:
        valor = 0
    if valor <= 0:
        errores.append(f"'{nombre}' debe ser un entero positivo.")
        return None
    return valor


def _fecha(args, nombre, errores):
    """Lee una fecha ISO (AAAA-MM-DD) opcional de la query."""
    texto = args.get(nombre)
    if texto is None or texto == "":
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:
        errores.append(f"'{nombre}' debe tener formato AAAA-MM-DD.")
        return None


def validar_filtros(args):
    """Valida los parámetros de query del listado de autorizaciones.

    Devuelve ``(filtros, errores)``. ``filtros`` tiene siempre las
    mismas claves, con ``None`` cuando el filtro no se envió.
    """
    errores = []
    filtros = {
        "fecha_desde": _fecha(args, "fecha_desde", errores),
        "fecha_hasta": _fecha(args, "fecha_hasta", errores),
        "sector_id": _entero_positivo(args, "sector_id", errores),
        "tipo_comida_id": _entero_positivo(args, "tipo_comida_id", errores),
        "tipo_menu_id": _entero_positivo(args, "tipo_menu_id", errores),
        "pagina": _entero_positivo(args, "pagina", errores) or 1,
        "por_pagina": _entero_positivo(args, "por_pagina", errores),
        "estado": None,
        "condicion": None,
        "agrupar": None,
    }
    estado = args.get("estado")
    if estado:
        if estado.lower() not in ESTADOS_FILTRO:
            errores.append("'estado' debe ser uno de: " + ", ".join(ESTADOS_FILTRO) + ".")
        else:
            filtros["estado"] = ESTADOS_FILTRO[estado.lower()]
    # Condición: se tolera "excepción" con tilde porque es como la escribe la
    # consigna; internamente se normaliza para comparar siempre igual.
    condicion = args.get("condicion")
    if condicion:
        normalizada = condicion.strip().lower().replace("ó", "o")
        if normalizada not in CONDICIONES_FILTRO:
            errores.append("'condicion' debe ser uno de: " + ", ".join(CONDICIONES_FILTRO) + ".")
        else:
            filtros["condicion"] = CONDICIONES_FILTRO[normalizada]
    agrupar = args.get("agrupar")
    if agrupar:
        if agrupar not in AGRUPACIONES:
            errores.append("'agrupar' solo admite el valor 'fecha'.")
        else:
            filtros["agrupar"] = agrupar
    if (
        filtros["fecha_desde"] and filtros["fecha_hasta"]
        and filtros["fecha_desde"] > filtros["fecha_hasta"]
    ):
        errores.append("'fecha_desde' no puede ser posterior a 'fecha_hasta'.")
    if filtros["por_pagina"] and filtros["por_pagina"] > POR_PAGINA_MAXIMO:
        errores.append(f"'por_pagina' no puede superar {POR_PAGINA_MAXIMO}.")
    # Con agrupar=fecha el rango es obligatorio (la consigna exige 400 si falta).
    if filtros["agrupar"] == "fecha" and (
            filtros["fecha_desde"] is None or filtros["fecha_hasta"] is None
    ):
        errores.append(
            "Con 'agrupar=fecha' son obligatorios 'fecha_desde' y 'fecha_hasta'."
        )
    return filtros, errores

def validar_motivo_obligatorio(motivo):
    """Valida el motivo de rechazo, que ahora es obligatorio.

    Devuelve ``(motivo_limpio, error)``. Un motivo ausente o vacío da error.
    """
    limpio, error = validar_motivo(motivo)
    if error:
        return None, error
    if limpio is None:
        return None, "El motivo de rechazo es obligatorio."
    return limpio, None


def validar_fecha_modificacion(valor):
    """Valida la versión del pedido que envía el cliente.

    Recibe el valor de ``fecha_modificacion`` tal como lo devuelve el GET
    (ISO 8601 con ``Z``), o ``null`` si el pedido nunca se modificó.
    Devuelve ``(fecha_utc_sin_zona_o_None, error)``, en el mismo formato
    en que se guarda en la base para poder compararla directamente.
    """
    if valor is None:
        return None, None
    if not isinstance(valor, str):
        return None, "'fecha_modificacion' debe ser texto ISO 8601 o null."
    try:
        fecha = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    except ValueError:
        return None, "'fecha_modificacion' debe tener formato ISO 8601."
    if fecha.tzinfo is None:
        return None, "'fecha_modificacion' debe indicar zona horaria (terminar en Z)."
    return fecha.astimezone(timezone.utc).replace(tzinfo=None), None

def validar_filtros_fechas(args):
    """Valida los filtros de ``/authorization-dates``: el rango es obligatorio."""
    filtros, errores = validar_filtros(args)
    if filtros["fecha_desde"] is None or filtros["fecha_hasta"] is None:
        errores.append("'fecha_desde' y 'fecha_hasta' son obligatorios.")
    return filtros, errores