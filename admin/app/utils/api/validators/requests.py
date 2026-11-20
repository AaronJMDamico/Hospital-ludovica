"""Validación de bodies y filtros para los pedidos nominados."""
from datetime import date, timedelta

COMIDAS = ("Desayuno", "Almuerzo", "Merienda", "Cena")
MENUS = ("general", "vegetariano", "celiaco")
ESTADOS = ("Confirmado", "Autorizado", "Rechazado")
PERIODICIDADES = ("diaria", "semanal", "mensual")
MAX_DIAS_RANGO = 31
MAX_ITEMS = 2000
MAX_DIAS_POR_PERIODICIDAD = {"diaria": 1, "semanal": 7, "mensual": MAX_DIAS_RANGO}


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


def _validar_fechas_excluidas(fechas, inicio, fin):
    """Valida y normaliza las fechas que se omiten de una carga periódica.

    Args:
        fechas: Valor recibido en ``fechas_excluidas`` o ``None`` si se omitió.
        inicio: Primer día del rango, si es una fecha válida.
        fin: Último día del rango, si es una fecha válida.

    Returns:
        Tupla con las fechas válidas y únicas, y los errores por exclusión.

    Raises:
        No lanza excepciones; devuelve los problemas dentro de la tupla.
    """
    if not isinstance(fechas, list):
        return [], [{"fecha": fechas, "motivo": "Debe ser una lista de fechas."}]

    normalizadas = []
    errores = []
    fechas_vistas = set()
    errores_vistos = set()

    def agregar_error(fecha, motivo):
        """Agrega un único detalle por combinación de fecha y motivo.

        Args:
            fecha: Valor recibido para identificar el día problemático.
            motivo: Explicación de la validación que no se cumple.

        Returns:
            None.

        Raises:
            No lanza excepciones.
        """
        clave = (repr(fecha), motivo)
        if clave not in errores_vistos:
            errores_vistos.add(clave)
            errores.append({"fecha": fecha, "motivo": motivo})

    for valor in fechas:
        fecha = _fecha_iso(valor)
        if fecha is None:
            agregar_error(valor, "Debe ser una fecha válida con formato AAAA-MM-DD.")
            continue
        if fecha in fechas_vistas:
            agregar_error(valor, "La fecha está repetida.")
            continue
        fechas_vistas.add(fecha)
        normalizadas.append(fecha)
        if inicio is not None and fin is not None and not inicio <= fecha <= fin:
            agregar_error(
                valor,
                "La fecha debe estar dentro del rango fecha_inicio-fecha_fin.",
            )

    if inicio is not None and fin is not None and fin >= inicio:
        cantidad_rango = (fin - inicio).days + 1
        dias_del_rango = {
            inicio + timedelta(days=offset)
            for offset in range(cantidad_rango)
        }
        if len(fechas_vistas.intersection(dias_del_rango)) == cantidad_rango:
            for fecha in sorted(fechas_vistas):
                if inicio <= fecha <= fin:
                    agregar_error(
                        fecha.isoformat(),
                        "Debe quedar al menos un día del período sin excluir.",
                    )

    return normalizadas, errores


def _validar_detalle_comidas(detalle):
    """Valida el detalle por comida y lo convierte a ítems planos."""
    if detalle is None:
        return [], {}
    if not isinstance(detalle, dict):
        return [], {"detalle": "El detalle debe ser un objeto con las comidas como claves."}
    convertidos = []
    errores = {}
    for clave, personas in detalle.items():
        comida = _canonizar_opcion(clave, COMIDAS)
        if comida is None:
            errores["detalle"] = f"Comida desconocida: {clave}."
            continue
        if not isinstance(personas, list):
            errores[f"detalle.{comida}"] = "Debe ser una lista de personas."
            continue
        for persona_id in personas:
            if (
                isinstance(persona_id, bool)
                or not isinstance(persona_id, int)
                or persona_id <= 0
            ):
                errores[f"detalle.{comida}"] = "Cada persona debe ser un entero positivo."
                continue
            convertidos.append({"persona_id": persona_id, "tipo_comida": comida})
    return convertidos, errores


def validar_creacion_pedidos(cuerpo):
    """Valida periodicidad, fechas e ítems de una creación de pedidos.

    El sector no forma parte del body y se obtiene del usuario autenticado.

    Args:
        cuerpo: Objeto JSON enviado para crear pedidos.

    Returns:
        Tupla con los datos normalizados y los errores encontrados.

    Raises:
        No lanza excepciones; devuelve los errores de validación.
    """
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}
    errores = {}
    permitidos = {
        "fecha_inicio", "fecha_fin", "items", "periodicidad", "detalle",
        "fechas_excluidas",
    }
    if "sector_id" in cuerpo:
        errores["sector_id"] = "El sector se obtiene del usuario autenticado."
    campos_desconocidos = set(cuerpo) - permitidos
    if campos_desconocidos:
        errores["cuerpo"] = (
            "El cuerpo contiene campos no permitidos: "
            + ", ".join(sorted(campos_desconocidos))
            + "."
        )

    periodicidad = _canonizar_opcion(cuerpo.get("periodicidad"), PERIODICIDADES)
    if periodicidad is None:
        errores["periodicidad"] = (
            "La periodicidad es obligatoria: debe ser diaria, semanal o mensual."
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
        else:
            maximo = MAX_DIAS_POR_PERIODICIDAD.get(periodicidad, MAX_DIAS_RANGO)
            if (fin - inicio).days + 1 > maximo:
                if maximo == 1:
                    errores["fecha_fin"] = (
                        "La periodicidad diaria admite una sola fecha."
                    )
                elif maximo == 7:
                    errores["fecha_fin"] = (
                        "La periodicidad semanal admite hasta 7 días."
                    )
                else:
                    errores["fecha_fin"] = (
                        f"El rango no puede superar {MAX_DIAS_RANGO} días."
                    )

    if "fechas_excluidas" in cuerpo:
        fechas_excluidas, errores_exclusiones = _validar_fechas_excluidas(
            cuerpo["fechas_excluidas"], inicio, fin
        )
    else:
        fechas_excluidas, errores_exclusiones = [], []
    if errores_exclusiones:
        errores["fechas_excluidas"] = errores_exclusiones

    crudos = []
    if isinstance(cuerpo.get("items"), list):
        crudos.extend(cuerpo.get("items"))
    elif "items" in cuerpo:
        errores["items"] = "Debe incluir al menos una persona y comida."
    convertidos, errores_detalle = _validar_detalle_comidas(cuerpo.get("detalle"))
    errores.update(errores_detalle)
    crudos.extend(convertidos)
    items, errores_items = _validar_items(crudos)
    errores.update(errores_items)
    return {
        "periodicidad": periodicidad,
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "items": items,
        "fechas_excluidas": fechas_excluidas,
    }, errores


def validar_actualizacion_pedido(cuerpo):
    """Valida los ítems que reemplazan el detalle de un pedido diario.

    Acepta los mismos campos que la creación; la fecha, si llega, debe
    resolver una única fecha y la periodicidad, si llega, debe ser válida.
    """
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}
    errores = {}
    if "sector_id" in cuerpo:
        errores["sector_id"] = "El sector se obtiene del usuario autenticado."
    permitidos = {"items", "detalle", "periodicidad", "fecha_inicio", "fecha_fin"}
    campos_desconocidos = set(cuerpo) - permitidos
    if campos_desconocidos:
        errores["cuerpo"] = (
            "El cuerpo contiene campos no permitidos: "
            + ", ".join(sorted(campos_desconocidos))
            + "."
        )
    if "periodicidad" in cuerpo:
        periodicidad = _canonizar_opcion(cuerpo.get("periodicidad"), PERIODICIDADES)
        if periodicidad is None:
            errores["periodicidad"] = "Debe ser diaria, semanal o mensual."
    inicio = fin = None
    if "fecha_inicio" in cuerpo or "fecha_fin" in cuerpo:
        inicio = _fecha_iso(cuerpo.get("fecha_inicio"))
        fin = _fecha_iso(cuerpo.get("fecha_fin"))
        if inicio is None:
            errores["fecha_inicio"] = "Debe ser una fecha válida con formato AAAA-MM-DD."
        if fin is None:
            errores["fecha_fin"] = "Debe ser una fecha válida con formato AAAA-MM-DD."
        if inicio is not None and fin is not None:
            if fin < inicio:
                errores["fecha_fin"] = "No puede ser anterior a fecha_inicio."
            elif fin != inicio:
                errores["fecha_fin"] = "El pedido tiene una única fecha."
    crudos = []
    if isinstance(cuerpo.get("items"), list):
        crudos.extend(cuerpo.get("items"))
    elif "items" in cuerpo:
        errores["items"] = "Debe incluir al menos una persona y comida."
    convertidos, errores_detalle = _validar_detalle_comidas(cuerpo.get("detalle"))
    errores.update(errores_detalle)
    crudos.extend(convertidos)
    items, errores_items = _validar_items(crudos)
    errores.update(errores_items)
    return {"items": items, "fecha": inicio or fin}, errores


def validar_filtros_pedidos(args):
    """Valida y normaliza los filtros opcionales del listado de pedidos.

    Args:
        args: Parámetros de consulta recibidos por el endpoint.

    Returns:
        Tupla con los filtros normalizados y un diccionario de errores por campo.

    Raises:
        No lanza excepciones; devuelve los errores de validación.
    """
    filtros = {
        "fecha_inicio": None,
        "fecha_fin": None,
        "tipo_comida": None,
        "tipo_menu": None,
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

    tipo_menu = args.get("tipo_menu")
    if tipo_menu is not None and tipo_menu.strip():
        valor_menu = tipo_menu.strip()
        if valor_menu.isdecimal():
            menu_id = int(valor_menu)
            if menu_id <= 0:
                errores["tipo_menu"] = (
                    "Debe ser un ID positivo o un nombre válido."
                )
            else:
                filtros["tipo_menu"] = menu_id
        else:
            menu = _canonizar_opcion(valor_menu, MENUS)
            if menu is None:
                errores["tipo_menu"] = (
                    "Debe ser un ID existente o uno de los nombres: "
                    "general, vegetariano o celiaco."
                )
            else:
                filtros["tipo_menu"] = menu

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
