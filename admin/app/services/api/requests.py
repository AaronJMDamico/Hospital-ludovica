"""Reglas de negocio para los pedidos nominados de los sectores."""
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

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
    StaffType,
)
from app.extensions import db
from app.services.audit import registrar_operacion
from app.utils.api.decorators import MENSAJE_PERMISO

ESTADO_CONFIRMADO = "Confirmado"
CONDICION_REGULAR = "Regular"
CONDICION_EXCEPCION = "Excepcion"
ORDEN_COMIDAS = ("Desayuno", "Almuerzo", "Merienda", "Cena")


class ErrorPedido(Exception):
    """Error de negocio de pedidos con el código HTTP y detalles de respuesta."""

    def __init__(self, codigo, mensaje, detalles=None):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def _estado(nombre):
    estado = db.session.scalar(
        db.select(RequestState).where(RequestState.nombre == nombre)
    )
    if estado is None:
        raise RuntimeError(f"Falta el estado de pedido '{nombre}' en el seed.")
    return estado


def _condicion(nombre):
    condicion = db.session.scalar(
        db.select(RequestCondition).where(RequestCondition.nombre == nombre)
    )
    if condicion is None:
        raise RuntimeError(
            f"Falta la condición de solicitud '{nombre}' en el seed."
        )
    return condicion


def _exigir_sector_activo(sector_id):
    sector = db.session.get(Sector, sector_id)
    if sector is None:
        raise ErrorPedido(403, "El usuario no tiene un sector válido asignado.")
    if not sector.activo:
        raise ErrorPedido(400, "No se pueden cargar pedidos para un sector inactivo.")
    return sector


def _cargar_personal(items, sector_id):
    persona_ids = {item["persona_id"] for item in items}
    personal = db.session.scalars(
        db.select(Staff)
        .where(Staff.id.in_(persona_ids))
        .options(selectinload(Staff.tipo_personal))
    ).all()
    por_id = {persona.id: persona for persona in personal}
    errores = {}

    for indice, item in enumerate(items):
        persona_id = item["persona_id"]
        persona = por_id.get(persona_id)
        campo = f"items[{indice}].persona_id"
        if persona is None:
            errores[campo] = "La persona indicada no existe."
        elif not persona.activo:
            errores[campo] = "No se puede incluir personal inactivo."
        elif persona.tipo_personal.requiere_sector:
            if persona.sector_id != sector_id:
                errores[campo] = (
                    "El personal fijo debe pertenecer al sector del usuario."
                )
        elif persona.tipo_personal.nombre.casefold() != "residente":
            errores[campo] = (
                "Solo el personal Residente puede incluirse sin sector fijo."
            )

    if errores:
        raise ErrorPedido(400, "Hay personas que no se pueden incluir.", errores)
    return por_id


def _cargar_comidas(items):
    nombres = {item["tipo_comida"] for item in items}
    comidas = db.session.scalars(
        db.select(FoodType).where(FoodType.nombre.in_(nombres))
    ).all()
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

    Toma un bloqueo por fila de cupo para que dos operaciones sobre el
    mismo sector y comida no clasifiquen a la vez y superen el cupo.
    Los bloqueos se toman siempre en el mismo orden (el fijo de las
    comidas) para evitar deadlocks. Sin fila de cupo no hay nada que
    bloquear y la capacidad es 0, que equivale a todo Excepción.
    """
    capacidades = {}
    ordenadas = sorted(comidas.values(), key=lambda c: ORDEN_COMIDAS.index(c.nombre))
    for comida in ordenadas:
        cupo = db.session.scalar(
            db.select(Quota)
            .where(
                Quota.sector_id == sector_id,
                Quota.tipo_comida_id == comida.id,
            )
            .with_for_update()
        )
        capacidades[comida.id] = cupo.cantidad if cupo is not None else 0
    return capacidades


def _expandir_fechas(periodicidad, fecha_inicio, fecha_fin):
    """Genera una fecha por cada día del rango, de forma inclusiva.

    Las tres periodicidades crean un pedido por día: lo que cambia es
    el rango máximo admitido para cada una, que se valida antes de
    llegar acá.
    """
    return [
        fecha_inicio + timedelta(days=offset)
        for offset in range((fecha_fin - fecha_inicio).days + 1)
    ]


def _crear_detalles(pedido, items, personal, comidas, excluye_pedido_id=None,
                  menus_guardados=None):
    """Crea los detalles con condición según el cupo vigente ya bloqueado.

    Recorre los ítems en orden de llegada: por cada tipo de comida, las
    primeras personas hasta cubrir el cupo quedan Regular y el resto
    Excepción. Cada persona ocupa una unidad sin mirar el menú, y el
    menú se toma de su ficha y queda guardado en el detalle.
    """
    condiciones = {
        CONDICION_REGULAR: _condicion(CONDICION_REGULAR),
        CONDICION_EXCEPCION: _condicion(CONDICION_EXCEPCION),
    }
    capacidades = _capacidades_bloqueadas(pedido.sector_id, comidas)
    fechas_sector_comida = {}
    for item in items:
        persona = personal[item["persona_id"]]
        comida = comidas[item["tipo_comida"]]
        clave = comida.id
        if clave not in fechas_sector_comida:
            stmt = (
                db.select(func.count(RequestDetail.id))
                .join(Request, Request.id == RequestDetail.pedido_id)
                .join(
                    RequestCondition,
                    RequestCondition.id == RequestDetail.condicion_id,
                )
                .where(
                    Request.sector_id == pedido.sector_id,
                    Request.fecha == pedido.fecha,
                    RequestDetail.tipo_comida_id == comida.id,
                    RequestCondition.nombre == CONDICION_REGULAR,
                )
            )
            if excluye_pedido_id is not None:
                stmt = stmt.where(Request.id != excluye_pedido_id)
            fechas_sector_comida[clave] = int(db.session.scalar(stmt) or 0)

        usados = fechas_sector_comida[clave]
        regular = usados < capacidades[comida.id]
        condicion = (
            condiciones[CONDICION_REGULAR]
            if regular
            else condiciones[CONDICION_EXCEPCION]
        )
        db.session.add(
            RequestDetail(
                pedido=pedido,
                persona_id=persona.id,
                tipo_comida_id=comida.id,
                tipo_menu_id=(
                    menus_guardados.get((persona.id, comida.id), persona.tipo_menu_id)
                    if menus_guardados is not None
                    else persona.tipo_menu_id
                ),
                condicion_id=condicion.id,
            )
        )
        if regular:
            fechas_sector_comida[clave] += 1


def _pedido_cargado(sector_id, pedido_id, ajeno_403=False):
    """Carga el pedido con sus relaciones; 404 si no existe.

    Con ajeno_403, un pedido existente de otro sector da 403 en vez
    de 404. Solo lo usa el GET de detalle; el resto sigue en 404.
    """
    stmt = (
        db.select(Request)
        .where(Request.id == pedido_id, Request.sector_id == sector_id)
        .options(
            selectinload(Request.detalles).options(
                selectinload(RequestDetail.persona),
                selectinload(RequestDetail.tipo_comida),
                selectinload(RequestDetail.tipo_menu),
                selectinload(RequestDetail.condicion),
                selectinload(RequestDetail.autorizacion_detalle),
            ),
            selectinload(Request.estado_pedido),
            selectinload(Request.sector),
        )
    )
    pedido = db.session.scalar(stmt)
    if pedido is None and ajeno_403:
        if db.session.get(Request, pedido_id) is not None:
            raise ErrorPedido(403, MENSAJE_PERMISO)
    if pedido is None:
        raise ErrorPedido(404, "El pedido no existe.")
    return pedido


def consulta_pedidos(sector_id, filtros):
    """Arma el listado paginado, siempre limitado al sector autenticado."""
    stmt = (
        db.select(Request)
        .where(Request.sector_id == sector_id)
        .options(
            selectinload(Request.detalles).options(
                selectinload(RequestDetail.tipo_comida),
                selectinload(RequestDetail.tipo_menu),
                selectinload(RequestDetail.condicion),
                selectinload(RequestDetail.autorizacion_detalle),
            ),
            selectinload(Request.estado_pedido),
            selectinload(Request.sector),
        )
        .order_by(Request.fecha.desc(), Request.id.desc())
    )
    if filtros.get("fecha_inicio") is not None:
        stmt = stmt.where(Request.fecha >= filtros["fecha_inicio"])
    if filtros.get("fecha_fin") is not None:
        stmt = stmt.where(Request.fecha <= filtros["fecha_fin"])
    if filtros.get("estado") is not None:
        stmt = stmt.where(
            Request.estado_pedido.has(
                RequestState.nombre == filtros["estado"]
            )
        )
    if filtros.get("tipo_comida") is not None:
        stmt = stmt.where(
            Request.detalles.any(
                RequestDetail.tipo_comida.has(
                    FoodType.nombre == filtros["tipo_comida"]
                )
            )
        )
    if filtros.get("tipo_menu") is not None:
        stmt = stmt.where(
            Request.detalles.any(
                RequestDetail.tipo_menu.has(
                    MenuType.nombre == filtros["tipo_menu"]
                )
            )
        )
    return stmt


def resumen_pedidos(sector_id, filtros):
    """Cuenta pedidos por estado y nominaciones por comida en todo el filtro."""
    condiciones = [Request.sector_id == sector_id]
    if filtros.get("fecha_inicio") is not None:
        condiciones.append(Request.fecha >= filtros["fecha_inicio"])
    if filtros.get("fecha_fin") is not None:
        condiciones.append(Request.fecha <= filtros["fecha_fin"])
    if filtros.get("estado") is not None:
        condiciones.append(
            Request.estado_pedido.has(
                RequestState.nombre == filtros["estado"]
            )
        )
    if filtros.get("tipo_comida") is not None:
        condiciones.append(
            Request.detalles.any(
                RequestDetail.tipo_comida.has(
                    FoodType.nombre == filtros["tipo_comida"]
                )
            )
        )
    if filtros.get("tipo_menu") is not None:
        condiciones.append(
            Request.detalles.any(
                RequestDetail.tipo_menu.has(
                    MenuType.nombre == filtros["tipo_menu"]
                )
            )
        )

    por_estado = db.session.execute(
        db.select(RequestState.nombre, func.count(Request.id))
        .join(Request, Request.estado_pedido_id == RequestState.id)
        .where(*condiciones)
        .group_by(RequestState.nombre)
    ).all()
    consulta_comidas = (
        db.select(FoodType.nombre, func.count(RequestDetail.id))
        .join(RequestDetail, RequestDetail.tipo_comida_id == FoodType.id)
        .join(Request, Request.id == RequestDetail.pedido_id)
        .where(*condiciones)
        .group_by(FoodType.nombre)
    )
    if filtros.get("tipo_comida") is not None:
        consulta_comidas = consulta_comidas.where(
            FoodType.nombre == filtros["tipo_comida"]
        )
    por_comida = db.session.execute(consulta_comidas).all()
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
    stmt = (
        db.select(Staff)
        .join(StaffType, Staff.tipo_personal_id == StaffType.id)
        .where(
            Staff.activo.is_(True),
            db.or_(
                db.and_(
                    StaffType.requiere_sector.is_(True),
                    Staff.sector_id == sector_id,
                ),
                db.and_(
                    StaffType.nombre == "Residente",
                    Staff.sector_id.is_(None),
                ),
            ),
        )
        .options(
            selectinload(Staff.tipo_personal),
            selectinload(Staff.tipo_menu),
        )
        .order_by(Staff.apellido, Staff.nombre, Staff.id)
    )
    return db.session.scalars(stmt).all()


def obtener_pedido(sector_id, pedido_id):
    """Obtiene el pedido y detalle solo si pertenece al sector autenticado."""
    return _pedido_cargado(sector_id, pedido_id)


def obtener_pedido_detalle(sector_id, pedido_id):
    """Obtiene el pedido para el GET de detalle: 403 si es de otro sector."""
    return _pedido_cargado(sector_id, pedido_id, ajeno_403=True)


def crear_pedidos(actor, sector_id, fecha_inicio, fecha_fin, items,
                  periodicidad="diaria"):
    """Crea un pedido por fecha según la periodicidad, en una sola transacción."""
    _exigir_sector_activo(sector_id)
    personal = _cargar_personal(items, sector_id)
    comidas = _cargar_comidas(items)
    dias = _expandir_fechas(periodicidad, fecha_inicio, fecha_fin)

    existentes = db.session.scalars(
        db.select(Request.fecha).where(
            Request.sector_id == sector_id,
            Request.fecha.in_(dias),
        )
    ).all()
    if existentes:
        raise ErrorPedido(
            409,
            "Ya existe un pedido para una o más fechas del rango.",
            {"fechas": [fecha.isoformat() for fecha in existentes]},
        )

    try:
        pedidos = []
        estado = _estado(ESTADO_CONFIRMADO)
        for fecha in dias:
            pedido = Request(
                fecha=fecha,
                sector_id=sector_id,
                estado_pedido_id=estado.id,
                creado_por_id=actor.id,
            )
            db.session.add(pedido)
            db.session.flush()
            _crear_detalles(pedido, items, personal, comidas)
            pedidos.append(pedido)
            registrar_operacion(
                actor.id,
                "pedido",
                pedido.id,
                "crear",
                {"fecha": fecha.isoformat(), "cantidad_detalles": len(items)},
            )
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ErrorPedido(
            409,
            "El pedido entra en conflicto con otro pedido o detalle existente.",
        ) from exc
    except Exception:
        db.session.rollback()
        raise
    return [_pedido_cargado(sector_id, pedido.id) for pedido in pedidos]


def exigir_pedido_modificable(sector_id, pedido_id):
    """Carga el pedido con bloqueo para PUT/DELETE: 404, 403 ajeno o 409.

    El bloqueo se toma antes de comprobar el estado para que una
    autorización concurrente no se pierda. La misma transacción sigue
    en actualizar/eliminar, que vuelven a verificar. Solo lo usan las
    vistas de la API; la web mantiene su 404.
    """
    pedido = db.session.execute(
        db.select(Request)
        .where(Request.id == pedido_id)
        .with_for_update()
    ).scalar_one_or_none()
    if pedido is None:
        raise ErrorPedido(404, "El pedido no existe.")
    if pedido.sector_id != sector_id:
        raise ErrorPedido(403, MENSAJE_PERMISO)
    if pedido.estado_pedido.nombre != ESTADO_CONFIRMADO:
        raise ErrorPedido(409, "El pedido ya fue autorizado o rechazado.")
    return pedido


def actualizar_pedido(actor, sector_id, pedido_id, items):
    """Reemplaza ítems de un pedido confirmado y recalcula sus condiciones."""
    _exigir_sector_activo(sector_id)
    pedido = db.session.execute(
        db.select(Request)
        .where(Request.id == pedido_id, Request.sector_id == sector_id)
        .with_for_update()
    ).scalar_one_or_none()
    if pedido is None:
        raise ErrorPedido(404, "El pedido no existe.")
    if pedido.estado_pedido.nombre != ESTADO_CONFIRMADO:
        raise ErrorPedido(
            409, "Solo se pueden modificar pedidos en estado Confirmado."
        )

    personal = _cargar_personal(items, sector_id)
    comidas = _cargar_comidas(items)
    anteriores = [
        {
            "persona_id": detalle.persona_id,
            "tipo_comida_id": detalle.tipo_comida_id,
        }
        for detalle in pedido.detalles
    ]
    menus_guardados = {
        (detalle.persona_id, detalle.tipo_comida_id): detalle.tipo_menu_id
        for detalle in pedido.detalles
    }
    try:
        pedido.detalles.clear()
        db.session.flush()
        _crear_detalles(
            pedido, items, personal, comidas, excluye_pedido_id=pedido.id,
            menus_guardados=menus_guardados,
        )
        pedido.modificado_por_id = actor.id
        registrar_operacion(
            actor.id,
            "pedido",
            pedido.id,
            "actualizar",
            {
                "fecha": pedido.fecha.isoformat(),
                "detalles_anteriores": anteriores,
                "cantidad_detalles_nuevos": len(items),
            },
        )
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ErrorPedido(
            409, "El pedido entra en conflicto con un detalle existente."
        ) from exc
    except Exception:
        db.session.rollback()
        raise
    return _pedido_cargado(sector_id, pedido.id)


def eliminar_pedido(actor, sector_id, pedido_id):
    """Elimina un pedido confirmado de forma transaccional y auditada."""
    pedido = db.session.execute(
        db.select(Request)
        .where(Request.id == pedido_id, Request.sector_id == sector_id)
        .with_for_update()
    ).scalar_one_or_none()
    if pedido is None:
        raise ErrorPedido(404, "El pedido no existe.")
    if pedido.estado_pedido.nombre != ESTADO_CONFIRMADO:
        raise ErrorPedido(
            409, "Solo se pueden eliminar pedidos en estado Confirmado."
        )
    fecha = pedido.fecha.isoformat()
    try:
        registrar_operacion(
            actor.id,
            "pedido",
            pedido.id,
            "eliminar",
            {
                "sector_id": pedido.sector_id,
                "fecha": fecha,
                "cantidad_detalles": len(pedido.detalles),
            },
        )
        db.session.delete(pedido)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
