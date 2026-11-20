"""Reglas de negocio para los pedidos nominados de los sectores."""
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError

from app.database.models import (
    FoodType,
    MenuType,
    Quota,
    Request,
    RequestCondition,
    RequestDetail,
    RequestState,
    Sector,
    Staff,
)
from app.database.transaction import transaccion
from app.services.api.authorizations import ZONA_NEGOCIO
from app.services.settings.configuration import obtener_ajustes
from app.utils.api.decorators import MENSAJE_PERMISO
from app.utils.api.validators.requests import MAX_DIAS_POR_PERIODICIDAD

ESTADO_CONFIRMADO = "Confirmado"
CONDICION_REGULAR = "Regular"
CONDICION_EXCEPCION = "Excepcion"
ORDEN_COMIDAS = ("Desayuno", "Almuerzo", "Merienda", "Cena")


def _ahora_negocio():
    """Obtiene el momento actual en la zona de negocio ya usada por la API.

    Returns:
        Momento actual en ``ZONA_NEGOCIO``, reemplazable en las pruebas.
    """
    return datetime.now(ZONA_NEGOCIO)


def _validar_fechas_habilitadas(fechas):
    """Rechaza fechas pasadas o cuyo corte del día anterior ya venció.

    Args:
        fechas: Fechas de pedido que deben estar habilitadas.

    Raises:
        ErrorPedido: Si una o más fechas ya pasaron o superaron el corte.
    """
    configuracion = obtener_ajustes()
    ahora = _ahora_negocio()
    bloqueadas = []
    for fecha in sorted(set(fechas)):
        if fecha < ahora.date():
            motivo = "La fecha ya pasó."
        else:
            limite = datetime.combine(
                fecha - timedelta(days=1),
                configuracion.horario_corte,
                tzinfo=ahora.tzinfo,
            )
            if ahora <= limite:
                continue
            motivo = "El horario de corte ya pasó."
        bloqueadas.append({"fecha": fecha.isoformat(), "motivo": motivo})
    if bloqueadas:
        raise ErrorPedido(
            400,
            "Una o más fechas del pedido ya no están habilitadas.",
            {"fechas": bloqueadas},
        )


class ErrorPedido(Exception):
    """Error de negocio de pedidos con el código HTTP y detalles de respuesta."""

    def __init__(self, codigo, mensaje, detalles=None):
        """Inicializa el error de pedido con código HTTP, mensaje y detalles."""
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def _estado(nombre):
    """Busca un estado de pedido por nombre o lanza RuntimeError si no existe."""
    estado = RequestState.find_by_name(nombre)
    if estado is None:
        raise RuntimeError(f"Falta el estado de pedido '{nombre}' en el seed.")
    return estado


def _condicion(nombre):
    """Busca una condición de pedido por nombre o lanza RuntimeError si no existe."""
    condicion = RequestCondition.find_by_name(nombre)
    if condicion is None:
        raise RuntimeError(f"Falta la condición de solicitud '{nombre}' en el seed.")
    return condicion


def _exigir_sector_activo(sector_id):
    """Verifica que el sector exista y se encuentre activo."""
    sector = Sector.find_by_id(sector_id)
    if sector is None:
        raise ErrorPedido(403, "El usuario no tiene un sector válido asignado.")
    if not sector.activo:
        raise ErrorPedido(400, "No se pueden cargar pedidos para un sector inactivo.")
    return sector


def _cargar_personal(items, sector_id):
    """Valida el personal y arma errores identificables por persona.

    Los Residentes activos pueden incluirse desde cualquier sector. El
    Personal Fijo debe pertenecer al sector del Jefe autenticado.

    Args:
        items: Nominaciones que se quieren cargar.
        sector_id: Sector obtenido del usuario autenticado.

    Returns:
        Diccionario de personal indexado por ID.

    Raises:
        ErrorPedido: Si falta una persona o está inactiva, fuera de sector
            o no es un tipo permitido.
    """
    persona_ids = {item["persona_id"] for item in items}
    por_id = {persona.id: persona for persona in Staff.find_by_ids(persona_ids)}
    errores = {}

    for item in items:
        persona_id = item["persona_id"]
        persona = por_id.get(persona_id)
        if persona is None:
            motivo = "La persona indicada no existe."
        elif not persona.activo:
            motivo = "No se puede incluir personal inactivo."
        elif persona.tipo_personal.requiere_sector:
            if persona.sector_id != sector_id:
                motivo = (
                    "El personal fijo debe pertenecer al sector del usuario."
                )
            else:
                motivo = None
        elif persona.tipo_personal.nombre.casefold() != "residente":
            motivo = (
                "Solo el personal Residente puede incluirse sin sector fijo."
            )
        else:
            motivo = None
        if motivo is not None:
            entrada = {"persona": {"id": persona_id}, "motivo": motivo}
            if persona is not None:
                entrada["persona"].update(
                    {"nombre": persona.nombre, "apellido": persona.apellido}
                )
            errores[persona_id] = entrada

    if errores:
        raise ErrorPedido(
            400,
            "Una o más personas no pueden incluirse.",
            {"personas": [errores[persona_id] for persona_id in sorted(errores)]},
        )
    return por_id


def _validar_conflictos_residentes(sector_id, fechas, items, personal, comidas,
                                   excluir_pedido_id=None):
    """Detecta asignaciones de comida incompatibles para Residentes.

    Ejecuta una consulta conjunta para todas las personas, fechas y comidas,
    excluye pedidos Rechazados y, durante un PUT, el pedido que se edita.

    Args:
        sector_id: Sector del Jefe que realiza la operación.
        fechas: Fechas que cubre el pedido o período.
        items: Nominaciones validadas.
        personal: Personas recuperadas por ``_cargar_personal``.
        comidas: Tipos de comida recuperados para los ítems.
        excluir_pedido_id: Pedido editado, si la operación es un PUT.

    Raises:
        ErrorPedido: Si hay una asignación de otro sector para la misma
            persona, fecha y comida.
    """
    residentes = [
        item for item in items
        if personal[item["persona_id"]].tipo_personal.es_residente()
    ]
    if not residentes:
        return

    objetivos = {
        (
            item["persona_id"],
            fecha,
            comidas[item["tipo_comida"]].id,
        )
        for item in residentes
        for fecha in fechas
    }
    filas = Request.conflictos_residentes(
        persona_ids={objetivo[0] for objetivo in objetivos},
        fechas={objetivo[1] for objetivo in objetivos},
        comida_ids={objetivo[2] for objetivo in objetivos},
        sector_id=sector_id,
        excluir_pedido_id=excluir_pedido_id,
    )
    conflictos = []
    for (
        persona_id, nombre, apellido, fecha, comida_id, tipo_comida,
        otro_sector_id, otro_sector_nombre,
    ) in filas:
        if (persona_id, fecha, comida_id) not in objetivos:
            continue
        conflictos.append(
            {
                "persona": {
                    "id": persona_id,
                    "nombre": nombre,
                    "apellido": apellido,
                },
                "fecha": fecha.isoformat(),
                "tipo_comida": tipo_comida,
                "sector": {
                    "id": otro_sector_id,
                    "nombre": otro_sector_nombre,
                },
            }
        )
    conflictos.sort(
        key=lambda fila: (
            fila["fecha"], fila["persona"]["apellido"].casefold(),
            fila["persona"]["nombre"].casefold(), fila["persona"]["id"],
            fila["tipo_comida"], fila["sector"]["id"],
        )
    )
    if conflictos:
        raise ErrorPedido(
            409,
            "Una o más personas residentes ya tienen asignada esa comida en la fecha indicada.",
            {"residentes": conflictos},
        )


def _cargar_comidas(items):
    """Valida y recupera los tipos de comida y menú solicitados en los renglones."""
    nombres = {item["tipo_comida"] for item in items}
    comidas = FoodType.find_by_names(nombres)
    por_nombre = {comida.nombre.casefold(): comida for comida in comidas}
    sin_comida = sorted(nombres - {comida.nombre for comida in comidas})
    if sin_comida:
        raise ErrorPedido(
            400,
            "Uno o más tipos de comida no existen en el catálogo.",
            {"tipo_comida": sin_comida},
        )
    return {
        item["tipo_comida"]: por_nombre[item["tipo_comida"].casefold()]
        for item in items
    }


def _capacidades_bloqueadas(sector_id, comidas):
    """Lee y bloquea los cupos del sector y devuelve ``{comida_id: cantidad}``.

    Los bloqueos se toman siempre en el mismo orden (el fijo de las
    comidas) para evitar deadlocks. Sin fila de cupo la capacidad es 0,
    que equivale a todo Excepción.
    """
    ordenadas = sorted(comidas.values(), key=lambda c: ORDEN_COMIDAS.index(c.nombre))
    return {
        comida.id: Quota.cantidad_bloqueada(sector_id, comida.id)
        for comida in ordenadas
    }


def _expandir_fechas(periodicidad, fecha_inicio, fecha_fin):
    """Genera una fecha por cada día del rango, de forma inclusiva."""
    return [
        fecha_inicio + timedelta(days=offset)
        for offset in range((fecha_fin - fecha_inicio).days + 1)
    ]


def _crear_detalles(pedido, items, personal, comidas):
    """Crea los detalles con condición según el cupo vigente ya bloqueado.

    Por cada tipo de comida, las primeras personas hasta cubrir el cupo
    quedan Regular y el resto Excepción. El menú se toma de la ficha de
    la persona, ya que esta función solo se usa para pedidos nuevos.

    Args:
        pedido: Pedido que recibirá los detalles.
        items: Nominaciones solicitadas.
        personal: Personal validado indexado por identificador.
        comidas: Tipos de comida validados indexados por nombre.

    Returns:
        None. Delega la persistencia de los detalles al modelo ``Request``.
    """
    condiciones = {
        CONDICION_REGULAR: _condicion(CONDICION_REGULAR),
        CONDICION_EXCEPCION: _condicion(CONDICION_EXCEPCION),
    }
    capacidades = _capacidades_bloqueadas(pedido.sector_id, comidas)
    usados_por_comida = {}
    solicitudes = []
    for item in items:
        persona = personal[item["persona_id"]]
        comida = comidas[item["tipo_comida"]]
        usados_por_comida.setdefault(comida.id, 0)

        regular = usados_por_comida[comida.id] < capacidades[comida.id]
        condicion = condiciones[CONDICION_REGULAR if regular else CONDICION_EXCEPCION]
        solicitudes.append({
            "persona_id": persona.id,
            "tipo_comida_id": comida.id,
            "tipo_menu_id": persona.tipo_menu_id,
            "condicion_id": condicion.id,
        })
        if regular:
            usados_por_comida[comida.id] += 1
    pedido.agregar_detalles(solicitudes)


def _recalcular_condiciones(pedido, detalles_ordenados, comidas):
    """Recalcula todas las condiciones con el cupo actual y el orden estable.

    Args:
        pedido: Pedido cuyos detalles se van a recalcular.
        detalles_ordenados: Filas ordenadas por incorporación.
        comidas: Tipos de comida incluidos en el pedido.

    Returns:
        None.
    """
    condiciones = {
        CONDICION_REGULAR: _condicion(CONDICION_REGULAR),
        CONDICION_EXCEPCION: _condicion(CONDICION_EXCEPCION),
    }
    capacidades = _capacidades_bloqueadas(pedido.sector_id, comidas)
    usados_por_comida = {}
    for detalle in detalles_ordenados:
        comida_id = detalle.tipo_comida_id
        cantidad_regular = usados_por_comida.get(comida_id, 0)
        es_regular = cantidad_regular < capacidades[comida_id]
        detalle.condicion_id = condiciones[
            CONDICION_REGULAR if es_regular else CONDICION_EXCEPCION
        ].id
        if es_regular:
            usados_por_comida[comida_id] = cantidad_regular + 1


def _pedido_cargado(sector_id, pedido_id, ajeno_403=False):
    """Carga el pedido con sus relaciones; 404 si no existe.

    Con ajeno_403, un pedido existente de otro sector da 403 en vez de 404.
    """
    pedido = Request.find_loaded(sector_id, pedido_id)
    if pedido is None and ajeno_403 and Request.find_by_id(pedido_id) is not None:
        raise ErrorPedido(403, MENSAJE_PERMISO)
    if pedido is None:
        raise ErrorPedido(404, "El pedido no existe.")
    return pedido


def consulta_pedidos(sector_id, filtros):
    """Arma el select del listado, siempre limitado al sector autenticado."""
    return Request.consulta_sector(sector_id, filtros)


def resolver_tipo_menu_filtro(valor):
    """Resuelve un filtro de menú por ID o nombre contra el catálogo vigente.

    Args:
        valor: Identificador entero o nombre normalizado del tipo de menú.

    Returns:
        El nombre canónico del menú existente, o ``None`` si no existe.

    Raises:
        No lanza excepciones.
    """
    if isinstance(valor, int):
        tipo_menu = MenuType.find_by_id(valor)
        return None if tipo_menu is None else tipo_menu.nombre

    nombre = valor.strip().casefold()
    tipo_menu = next(
        (
            tipo for tipo in MenuType.listar()
            if tipo.nombre.strip().casefold() == nombre
        ),
        None,
    )
    return None if tipo_menu is None else tipo_menu.nombre


def pedidos_paginados(sector_id, filtros, page=1, per_page=25):
    """Página de pedidos del sector autenticado para la interfaz web."""
    return Request.paginar_sector(sector_id, filtros, page, per_page)


def resumen_pedido(pedido, filtros=None):
    """Resume cantidades de un pedido por tipo de comida y menú con condición y autorización.

    Si hay filtros de comida o menú, solo cuentan las solicitudes que
    los cumplen; sin filtros cuenta todas las nominadas.

    Args:
        pedido: Instancia de ``Request`` con sus detalles cargados.
        filtros: Diccionario opcional con ``tipo_comida`` y/o ``tipo_menu``.

    Returns:
        Diccionario con totales de ``solicitadas``, ``regulares``,
        ``excepciones``, ``autorizadas``, ``por_tipo_comida`` y ``por_tipo_menu``.
    """
    filtros = filtros or {}
    por_comida = {}
    por_menu = {}
    for detalle in pedido.detalles:
        nombre_comida = detalle.tipo_comida.nombre
        nombre_menu = detalle.tipo_menu.nombre
        if (
            filtros.get("tipo_comida") is not None
            and nombre_comida != filtros["tipo_comida"]
        ):
            continue
        if (
            filtros.get("tipo_menu") is not None
            and nombre_menu != filtros["tipo_menu"]
        ):
            continue
        fila = por_comida.setdefault(
            nombre_comida,
            {
                "tipo_comida": nombre_comida,
                "solicitadas": 0,
                "regulares": 0,
                "excepciones": 0,
                "autorizadas": 0,
                "no_autorizadas": 0,
            },
        )
        fila_menu = por_menu.setdefault(
            nombre_menu,
            {
                "tipo_menu": nombre_menu,
                "solicitadas": 0,
                "regulares": 0,
                "excepciones": 0,
                "autorizadas": 0,
                "no_autorizadas": 0,
            },
        )
        for actual in (fila, fila_menu):
            actual["solicitadas"] += 1
            if detalle.condicion and detalle.condicion.nombre == CONDICION_REGULAR:
                actual["regulares"] += 1
            else:
                actual["excepciones"] += 1
            if pedido.estado_pedido.nombre != ESTADO_CONFIRMADO:
                autorizada = bool(
                    detalle.autorizacion_detalle
                    and detalle.autorizacion_detalle.autorizada
                )
                actual["autorizadas" if autorizada else "no_autorizadas"] += 1
            else:
                actual["no_autorizadas"] += 1

    return {
        "solicitadas": sum(fila["solicitadas"] for fila in por_comida.values()),
        "regulares": sum(fila["regulares"] for fila in por_comida.values()),
        "excepciones": sum(fila["excepciones"] for fila in por_comida.values()),
        "autorizadas": (
            None
            if pedido.estado_pedido.nombre == ESTADO_CONFIRMADO
            else sum(fila["autorizadas"] for fila in por_comida.values())
        ),
        "por_tipo_comida": list(por_comida.values()),
        "por_tipo_menu": sorted(
            por_menu.values(), key=lambda fila: fila["tipo_menu"]
        ),
    }


def resumen_pedidos(sector_id, filtros):
    """Cuenta pedidos por estado y nominaciones por comida en todo el filtro."""
    por_estado = Request.conteo_por_estado(sector_id, filtros)
    por_comida = RequestDetail.conteo_por_comida(sector_id, filtros)
    return {
        "pedidos": sum(cantidad for _, cantidad in por_estado),
        "por_estado": [
            {"estado": nombre, "pedidos": cantidad}
            for nombre, cantidad in sorted(por_estado)
        ],
        "por_tipo_comida": [
            {"tipo_comida": nombre, "solicitadas": cantidad}
            for nombre, cantidad in sorted(por_comida)
        ],
    }


def personal_disponible(sector_id):
    """Lista personal activo fijo del sector más residentes activos."""
    return Staff.find_available_by_sector(sector_id)


def cupos_del_sector(sector_id):
    """Lista los cupos del sector para mostrarlos en el formulario."""
    return Quota.find_by_sector(sector_id)


def validar_rango_fechas(periodicidad, fecha_inicio, fecha_fin):
    """Regla de dominio: el rango no puede superar lo que admite la periodicidad."""
    if fecha_fin < fecha_inicio:
        raise ErrorPedido(400, "La fecha de fin no puede ser anterior a la de inicio.")
    maximo = MAX_DIAS_POR_PERIODICIDAD[periodicidad]
    if (fecha_fin - fecha_inicio).days + 1 > maximo:
        raise ErrorPedido(
            400, f"La periodicidad {periodicidad} admite hasta {maximo} día(s)."
        )


def obtener_pedido(sector_id, pedido_id):
    """Obtiene el pedido y detalle solo si pertenece al sector autenticado."""
    return _pedido_cargado(sector_id, pedido_id)


def obtener_pedido_detalle(sector_id, pedido_id):
    """Obtiene el pedido para el GET de detalle: 403 si es de otro sector."""
    return _pedido_cargado(sector_id, pedido_id, ajeno_403=True)


def crear_pedidos(actor, sector_id, fecha_inicio, fecha_fin, items,
                  periodicidad="diaria", *, fechas_excluidas=None):
    """Crea todos los pedidos del período o ninguno.

    Valida las personas y comidas, consulta en una sola operación todos los
    conflictos del sector y persiste el período dentro de una transacción.

    Args:
        actor: Usuario autenticado que registra los pedidos.
        sector_id: Sector obtenido del usuario autenticado.
        fecha_inicio: Primer día del período, inclusive.
        fecha_fin: Último día del período, inclusive.
        items: Nominaciones comunes a cada fecha del período.
        periodicidad: Tipo de período solicitado.
        fechas_excluidas: Fechas del rango que no deben generar pedidos.

    Returns:
        Pedidos creados con sus relaciones cargadas.

    Raises:
        ErrorPedido: Si la solicitud es inválida o hay fechas ocupadas.
    """
    validar_rango_fechas(periodicidad, fecha_inicio, fecha_fin)
    dias_rango = _expandir_fechas(periodicidad, fecha_inicio, fecha_fin)
    excluidas = set(fechas_excluidas or ())
    dias = [fecha for fecha in dias_rango if fecha not in excluidas]
    if not dias:
        raise ErrorPedido(
            400,
            "Solicitud inválida",
            {
                "fechas_excluidas": [
                    {
                        "fecha": fecha.isoformat(),
                        "motivo": "Debe quedar al menos un día del período sin excluir.",
                    }
                    for fecha in dias_rango
                ]
            },
        )
    _validar_fechas_habilitadas(dias)
    personal = _cargar_personal(items, sector_id)
    comidas = _cargar_comidas(items)
    _exigir_sector_activo(sector_id)

    conflictos = Request.conflictos_por_fecha(sector_id, dias)
    if conflictos:
        raise ErrorPedido(
            409,
            "Ya existe un pedido del sector para una o más fechas del período.",
            {
                "fechas": [
                    {"fecha": fecha.isoformat(), "request_id": pedido_id}
                    for fecha, pedido_id in conflictos
                ]
            },
        )
    _validar_conflictos_residentes(
        sector_id, dias, items, personal, comidas
    )

    pedidos = []
    try:
        with transaccion():
            estado = _estado(ESTADO_CONFIRMADO)
            for fecha in dias:
                pedido = Request.crear(fecha, sector_id, estado.id, actor.id)
                _crear_detalles(pedido, items, personal, comidas)
                pedidos.append(pedido)
                pedido.registrar_operacion(
                    actor.id, "crear",
                    {"fecha": fecha.isoformat(), "cantidad_detalles": len(items)},
                )
    except IntegrityError as exc:
        conflictos = Request.conflictos_por_fecha(sector_id, dias)
        if conflictos:
            detalles = {
                "fechas": [
                    {"fecha": fecha.isoformat(), "request_id": pedido_id}
                    for fecha, pedido_id in conflictos
                ]
            }
            mensaje = (
                "Ya existe un pedido del sector para una o más fechas del período."
            )
        else:
            detalles = None
            mensaje = "El pedido entra en conflicto con otro pedido o detalle existente."
        raise ErrorPedido(
            409,
            mensaje,
            detalles,
        ) from exc
    return [_pedido_cargado(sector_id, pedido.id) for pedido in pedidos]


def _pedido_bloqueado_del_sector(sector_id, pedido_id):
    """Busca un pedido bloqueado y valida que pertenezca al sector indicado.

    Args:
        sector_id: Identificador del sector autenticado.
        pedido_id: Identificador del pedido que se busca.

    Returns:
        El pedido bloqueado para evitar cambios concurrentes.

    Raises:
        ErrorPedido: Si el pedido no existe (404) o pertenece a otro sector (403).
    """
    pedido = Request.find_by_id_locked(pedido_id)
    if pedido is None:
        raise ErrorPedido(404, "El pedido no existe.")
    if pedido.sector_id != sector_id:
        raise ErrorPedido(403, MENSAJE_PERMISO)
    return pedido


def actualizar_pedido(actor, sector_id, pedido_id, items, fecha=None):
    """Reemplaza ítems de un pedido confirmado y recalcula sus condiciones.

    Valida el personal y las asignaciones cruzadas de Residentes antes de
    vaciar o modificar los detalles del pedido.

    Args:
        actor: Usuario autenticado que actualiza el pedido.
        sector_id: Sector obtenido del usuario autenticado.
        pedido_id: Identificador del pedido que se reemplaza.
        items: Nominaciones nuevas para la fecha del pedido.
        fecha: Fecha opcional enviada por el cliente para contrastar.

    Returns:
        Pedido actualizado con sus relaciones cargadas.

    Raises:
        ErrorPedido: Si los datos son inválidos, el pedido no existe (404),
            pertenece a otro sector (403), no está Confirmado (409), venció
            el corte (400) o existe un conflicto de asignación (409).
    """
    personal = _cargar_personal(items, sector_id)
    comidas = _cargar_comidas(items)
    _exigir_sector_activo(sector_id)
    pedido = _pedido_bloqueado_del_sector(sector_id, pedido_id)
    if pedido.estado_pedido.nombre != ESTADO_CONFIRMADO:
        raise ErrorPedido(
            409, "Solo se pueden modificar pedidos en estado Confirmado."
        )
    _validar_fechas_habilitadas([pedido.fecha])
    if fecha is not None and fecha != pedido.fecha:
        raise ErrorPedido(
            400,
            "La fecha enviada no coincide con la del pedido.",
            {"fecha": "La fecha enviada no coincide con la del pedido."},
        )
    _validar_conflictos_residentes(
        sector_id,
        [pedido.fecha],
        items,
        personal,
        comidas,
        excluir_pedido_id=pedido.id,
    )
    detalles_existentes = sorted(pedido.detalles, key=lambda detalle: detalle.id)
    anteriores = [
        {"persona_id": detalle.persona_id,
         "tipo_comida_id": detalle.tipo_comida_id}
        for detalle in detalles_existentes
    ]
    por_clave = {
        (detalle.persona_id, detalle.tipo_comida_id): detalle
        for detalle in detalles_existentes
    }
    claves_deseadas = {
        (item["persona_id"], comidas[item["tipo_comida"]].id)
        for item in items
    }
    conservados = [
        detalle for detalle in detalles_existentes
        if (detalle.persona_id, detalle.tipo_comida_id) in claves_deseadas
    ]
    nuevos = []
    detalles_a_quitar = [
        detalle for detalle in detalles_existentes
        if (detalle.persona_id, detalle.tipo_comida_id) not in claves_deseadas
    ]
    try:
        with transaccion():
            pedido.quitar_detalles(detalles_a_quitar)
            solicitudes_nuevas = []
            for item in items:
                persona_id = item["persona_id"]
                comida_id = comidas[item["tipo_comida"]].id
                if (persona_id, comida_id) in por_clave:
                    continue
                solicitudes_nuevas.append({
                    "persona_id": persona_id,
                    "tipo_comida_id": comida_id,
                    "tipo_menu_id": personal[persona_id].tipo_menu_id,
                })
            nuevos = pedido.agregar_detalles(solicitudes_nuevas)
            _recalcular_condiciones(
                pedido,
                [*conservados, *nuevos],
                comidas,
            )
            pedido.marcar_modificado(
                actor.id,
                _ahora_negocio().astimezone(timezone.utc).replace(tzinfo=None),
            )
            pedido.registrar_operacion(
                actor.id, "actualizar",
                {
                    "fecha": pedido.fecha.isoformat(),
                    "detalles_anteriores": anteriores,
                    "cantidad_detalles_nuevos": len(nuevos),
                },
            )
    except IntegrityError as exc:
        raise ErrorPedido(
            409, "El pedido entra en conflicto con un detalle existente."
        ) from exc
    return _pedido_cargado(sector_id, pedido.id)


def eliminar_pedido(actor, sector_id, pedido_id):
    """Elimina un pedido confirmado de forma transaccional y auditada.

    Args:
        actor: Usuario autenticado que elimina el pedido.
        sector_id: Sector obtenido del usuario autenticado.
        pedido_id: Identificador del pedido que se elimina.

    Returns:
        None.

    Raises:
        ErrorPedido: Si el pedido falta, pertenece a otro sector, no está
            Confirmado o venció su fecha de corte.
    """
    pedido = _pedido_bloqueado_del_sector(sector_id, pedido_id)
    if pedido.estado_pedido.nombre != ESTADO_CONFIRMADO:
        raise ErrorPedido(
            409, "Solo se pueden eliminar pedidos en estado Confirmado."
        )
    _validar_fechas_habilitadas([pedido.fecha])
    fecha = pedido.fecha.isoformat()
    with transaccion():
        pedido.registrar_operacion(
            actor.id, "eliminar",
            {
                "sector_id": pedido.sector_id,
                "fecha": fecha,
                "cantidad_detalles": len(pedido.detalles),
            },
        )
        pedido.remover()
