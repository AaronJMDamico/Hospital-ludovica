"""Servicio de autorización y rechazo de pedidos (Servicio de Alimentación).

Un pedido en estado Confirmado está pendiente. Resolverlo agrega filas
(``Authorization`` y ``AuthorizationDetail``) y cambia solo su estado:
las solicitudes originales (``RequestDetail``) nunca se modifican.
"""
from sqlalchemy import and_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.database.models import (
    Authorization,
    AuthorizationDetail,
    Request,
    RequestDetail,
    RequestState,
)
from app.extensions import db
from app.services.audit import registrar_operacion
from app.services.users.management import ReglaError
from app.utils.api.validators.authorization_validators import validar_decisiones, validar_motivo

ESTADO_CONFIRMADO = "Confirmado"
ESTADO_AUTORIZADO = "Autorizado"
ESTADO_RECHAZADO = "Rechazado"

PERMISO_AUTORIZAR = "pedido_autorizar"
PERMISO_RECHAZAR = "pedido_rechazar"


class AutorizacionError(ReglaError):
    """Error base de las reglas de autorización; trae su código HTTP."""

    codigo_http = 400

    def __init__(self, mensaje, detalles=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.detalles = detalles


class AutorizacionPermisoError(AutorizacionError):
    """El actor no tiene el permiso necesario."""

    codigo_http = 403


class PedidoNoEncontradoError(AutorizacionError):
    """El pedido no existe."""

    codigo_http = 404

    def __init__(self):
        super().__init__("El recurso no existe")


class PedidoYaResueltoError(AutorizacionError):
    """El pedido ya fue autorizado o rechazado."""

    codigo_http = 409


class AutorizacionDatosError(AutorizacionError):
    """Los datos enviados son inválidos."""

    codigo_http = 400


# --- Consultas -------------------------------------------------------------

def _estado(nombre):
    """Devuelve el estado de pedido con ese nombre (debe estar seedado)."""
    estado = db.session.scalar(
        db.select(RequestState).where(RequestState.nombre == nombre)
    )
    if estado is None:
        raise RuntimeError(f"Falta el estado de pedido '{nombre}' en el seed.")
    return estado


def _condiciones(filtros):
    """Arma la lista de condiciones SQL a partir de los filtros validados."""
    condiciones = []
    if filtros.get("fecha_desde"):
        condiciones.append(Request.fecha >= filtros["fecha_desde"])
    if filtros.get("fecha_hasta"):
        condiciones.append(Request.fecha <= filtros["fecha_hasta"])
    if filtros.get("sector_id"):
        condiciones.append(Request.sector_id == filtros["sector_id"])
    if filtros.get("estado"):
        nombre = filtros["estado"].capitalize()
        condiciones.append(
            Request.estado_pedido.has(RequestState.nombre == nombre)
        )
    del_detalle = []
    if filtros.get("tipo_comida_id"):
        del_detalle.append(RequestDetail.tipo_comida_id ==
                           filtros["tipo_comida_id"])
    if filtros.get("tipo_menu_id"):
        del_detalle.append(RequestDetail.tipo_menu_id ==
                           filtros["tipo_menu_id"])
    if del_detalle:
        condiciones.append(Request.detalles.any(and_(*del_detalle)))
    return condiciones


def listar_pedidos(filtros, pagina, por_pagina):
    """Lista pedidos filtrados, del más reciente al más antiguo.

    Devuelve el objeto de paginación de Flask-SQLAlchemy.
    """
    consulta = db.select(Request).options(
        selectinload(Request.detalles).options(
            selectinload(RequestDetail.autorizacion_detalle),
            selectinload(RequestDetail.tipo_comida),
            selectinload(RequestDetail.tipo_menu),
        ),
        selectinload(Request.sector),
        selectinload(Request.estado_pedido),
    )
    for condicion in _condiciones(filtros):
        consulta = consulta.where(condicion)
    consulta = consulta.order_by(
        Request.fecha.desc(), Request.sector_id, Request.id)
    return db.paginate(consulta, page=pagina, per_page=por_pagina, error_out=False)


def fechas_con_pedidos(filtros, pagina, por_pagina):
    """Lista solo las fechas que tienen pedidos, con el conteo por estado.

    Devuelve ``(items, total)`` ya recortado a la página pedida.
    """
    consulta = db.select(
        Request.fecha, RequestState.nombre, func.count(Request.id)
    ).join(RequestState, Request.estado_pedido_id == RequestState.id)
    for condicion in _condiciones(filtros):
        consulta = consulta.where(condicion)
    consulta = consulta.group_by(Request.fecha, RequestState.nombre).order_by(
        Request.fecha.desc()
    )
    por_fecha = {}
    for fecha, estado, cantidad in db.session.execute(consulta).all():
        fila = por_fecha.setdefault(
            fecha,
            {"fecha": fecha, "pedidos": 0, "confirmado": 0,
             "autorizado": 0, "rechazado": 0},
        )
        fila["pedidos"] += cantidad
        fila[estado.lower()] = cantidad
    filas = list(por_fecha.values())
    inicio = (pagina - 1) * por_pagina
    return filas[inicio:inicio + por_pagina], len(filas)


def obtener_pedido(pedido_id):
    """Devuelve un pedido por id o lanza ``PedidoNoEncontradoError``."""
    pedido = db.session.get(Request, pedido_id)
    if pedido is None:
        raise PedidoNoEncontradoError()
    return pedido


def calcular_totales(pedido):
    """Calcula los totales pedidos y autorizados a partir de las solicitudes.

    Las autorizadas son ``None`` mientras el pedido está pendiente, y se
    cuentan solo las solicitudes marcadas como autorizadas una vez
    resuelto (un pedido rechazado tiene 0).
    """
    pendiente = pedido.estado_pedido.nombre == ESTADO_CONFIRMADO
    grupos = {}
    for detalle in pedido.detalles:
        clave = (detalle.tipo_comida.nombre, detalle.tipo_menu.nombre)
        grupo = grupos.setdefault(clave, {"pedidas": 0, "autorizadas": 0})
        grupo["pedidas"] += 1
        aut = detalle.autorizacion_detalle
        if aut is not None and aut.autorizada:
            grupo["autorizadas"] += 1
    por_comida_menu = [
        {
            "tipo_comida": comida,
            "tipo_menu": menu,
            "pedidas": datos["pedidas"],
            "autorizadas": None if pendiente else datos["autorizadas"],
        }
        for (comida, menu), datos in sorted(grupos.items())
    ]
    return {
        "pedidas": sum(g["pedidas"] for g in grupos.values()),
        "autorizadas": None if pendiente else sum(
            g["autorizadas"] for g in grupos.values()
        ),
        "por_comida_menu": por_comida_menu,
    }


# --- Operaciones -----------------------------------------------------------

def _exigir_permiso(actor, permiso):
    """Lanza 403 si el actor no tiene el permiso."""
    if actor is None or not actor.has_permission(permiso):
        raise AutorizacionPermisoError(
            "No tenés permiso para realizar esta acción.")


def _pedido_pendiente(pedido_id):
    """Bloquea y devuelve el pedido si existe y sigue Confirmado (404 / 409)."""
    pedido = db.session.execute(
        db.select(Request).where(Request.id == pedido_id).with_for_update()
    ).scalar_one_or_none()
    if pedido is None:
        raise PedidoNoEncontradoError()
    if pedido.estado_pedido.nombre != ESTADO_CONFIRMADO:
        raise PedidoYaResueltoError(
            f"El pedido ya fue resuelto (estado: {pedido.estado_pedido.nombre})."
        )
    return pedido


def resolver_pedido(actor, pedido_id, solicitudes):
    """Autoriza un pedido decidiendo cada solicitud nominada.

    ``solicitudes`` es la lista ``[{"detalle_id", "autorizada"}]`` y debe
    cubrir todas las solicitudes del pedido. Todo o nada: ante cualquier
    error no se guarda nada. Devuelve el pedido actualizado.
    """
    _exigir_permiso(actor, PERMISO_AUTORIZAR)
    try:
        pedido = _pedido_pendiente(pedido_id)
        decisiones, errores = validar_decisiones(solicitudes)
        if errores:
            raise AutorizacionDatosError("Solicitud inválida", errores)
        ids_pedido = {detalle.id for detalle in pedido.detalles}
        ajenas = sorted(set(decisiones) - ids_pedido)
        if ajenas:
            raise AutorizacionDatosError(
                "Hay solicitudes que no pertenecen al pedido.",
                {"detalle_ids": ajenas},
            )
        faltantes = sorted(ids_pedido - set(decisiones))
        if faltantes:
            raise AutorizacionDatosError(
                "Faltan decisiones para solicitudes del pedido.",
                {"detalle_ids": faltantes},
            )
        autorizacion = Authorization(pedido_id=pedido.id, usuario_id=actor.id)
        db.session.add(autorizacion)
        db.session.flush()
        for detalle_id, autorizada in decisiones.items():
            db.session.add(AuthorizationDetail(
                autorizacion_id=autorizacion.id,
                pedido_detalle_id=detalle_id,
                autorizada=autorizada,
            ))
        pedido.estado_pedido_id = _estado(ESTADO_AUTORIZADO).id
        cantidad = sum(1 for valor in decisiones.values() if valor)
        registrar_operacion(
            actor.id, "pedido", pedido.id, "autorizar",
            {"autorizadas": cantidad, "no_autorizadas": len(
                decisiones) - cantidad},
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise PedidoYaResueltoError("El pedido ya fue resuelto.")
    except Exception:
        db.session.rollback()
        raise
    return db.session.get(Request, pedido_id)


def rechazar_pedido(actor, pedido_id, motivo=None):
    """Rechaza un pedido completo, con motivo opcional. Devuelve el pedido."""
    _exigir_permiso(actor, PERMISO_RECHAZAR)
    try:
        pedido = _pedido_pendiente(pedido_id)
        motivo, error = validar_motivo(motivo)
        if error:
            raise AutorizacionDatosError("Solicitud inválida", [error])
        db.session.add(Authorization(
            pedido_id=pedido.id, usuario_id=actor.id, motivo_rechazo=motivo
        ))
        pedido.estado_pedido_id = _estado(ESTADO_RECHAZADO).id
        registrar_operacion(
            actor.id, "pedido", pedido.id, "rechazar", {"motivo": motivo}
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise PedidoYaResueltoError("El pedido ya fue resuelto.")
    except Exception:
        db.session.rollback()
        raise
    return db.session.get(Request, pedido_id)
