"""Servicio de autorización y rechazo de pedidos (Servicio de Alimentación).

Un pedido en estado Confirmado está pendiente. Resolverlo agrega filas
(``Authorization`` y ``AuthorizationDetail``) y cambia solo su estado:
las solicitudes originales (``RequestDetail``) nunca se modifican.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.database.transaction import transaccion
from app.services.audit import registrar_operacion
from sqlalchemy.exc import IntegrityError
from app.database.models import Authorization, AuthorizationDetail, Request
from app.database.models.catalogues import RequestState
from app.services.users.management import ReglaError
from app.utils.api.validators.authorization_validators import (
    validar_decisiones,
    validar_motivo_obligatorio,
)
from app.database.models.configuration import Configuration
from app.utils.api.validators.authorization_validators import POR_PAGINA_MAXIMO

ESTADO_CONFIRMADO = "Confirmado"
ESTADO_AUTORIZADO = "Autorizado"
ESTADO_RECHAZADO = "Rechazado"
# Criterio único para "día anterior": la misma zona que usa el cálculo de cupos.
ZONA_NEGOCIO = ZoneInfo("America/Argentina/Buenos_Aires")

PERMISO_AUTORIZAR = "pedido_autorizar"
PERMISO_RECHAZAR = "pedido_rechazar"


class AutorizacionError(ReglaError):
    """Error base de las reglas de autorización; trae su código HTTP."""

    codigo_http = 400

    def __init__(self, mensaje, detalles=None):
        """Inicializa el error de autorización con mensaje y detalles opcionales."""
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
        """Inicializa el error 404 cuando el pedido no existe."""
        super().__init__("El recurso no existe")


class PedidoYaResueltoError(AutorizacionError):
    """El pedido ya fue autorizado o rechazado."""

    codigo_http = 409


class AutorizacionDatosError(AutorizacionError):
    """Los datos enviados son inválidos."""

    codigo_http = 400

class ConflictoAutorizacionError(AutorizacionError):
    """El estado del pedido o su versión impiden la operación."""

    codigo_http = 409

def _estado(nombre):
    """Devuelve el estado de pedido con ese nombre (debe estar seedado)."""
    estado = RequestState.find_by_name(nombre)
    if estado is None:
        raise RuntimeError(f"Falta el estado de pedido '{nombre}' en el seed.")
    return estado


def listar_pedidos(filtros, pagina, por_pagina):
    """Lista pedidos filtrados, del más reciente al más antiguo.

    Devuelve el objeto de paginación de Flask-SQLAlchemy.
    """
    return Request.listar_para_autorizacion(filtros, pagina, por_pagina)


def fechas_con_pedidos(filtros, pagina, por_pagina):
    """Lista solo las fechas con pedidos, con pendientes, autorizados y rechazados.

    Devuelve ``(items, total)``. Las claves del modelo se renombran a los
    nombres que pide la consigna.
    """
    filas, total = Request.fechas_con_pedidos_para_autorizacion(
        filtros, pagina, por_pagina
    )
    items = [
        {
            "fecha": fila["fecha"],
            "pedidos": fila["pedidos"],
            "pendientes": fila["confirmado"],
            "autorizados": fila["autorizado"],
            "rechazados": fila["rechazado"],
        }
        for fila in filas
    ]
    return items, total


def obtener_pedido(pedido_id):
    """Devuelve un pedido por id o lanza ``PedidoNoEncontradoError``."""
    pedido = Request.find_by_id(pedido_id)
    if pedido is None:
        raise PedidoNoEncontradoError()
    return pedido


def calcular_totales(pedido):
    """Delega en el modelo el cálculo de cantidades del pedido."""
    return AuthorizationDetail.calcular_totales(pedido)


# --- Operaciones -----------------------------------------------------------

def _exigir_permiso(actor, permiso):
    """Lanza 403 si el actor no tiene el permiso."""
    if actor is None or not actor.has_permission(permiso):
        raise AutorizacionPermisoError(
            "No tenés permiso para realizar esta acción.")


def _hoy():
    """Fecha actual en la zona de negocio."""
    return datetime.now(ZONA_NEGOCIO).date()

def fecha_actual():
    """Fecha actual del negocio, para que el cliente no dependa de su reloj."""
    return _hoy()


def es_dia_anterior(fecha):
    """Indica si la fecha es previa a hoy, es decir, período de solo lectura.

    Es la única definición de "día anterior": la usan las reglas de
    autorización y la respuesta de la API, así que no pueden contradecirse.
    """
    return fecha < _hoy()

def _ahora():
    """Momento actual en UTC sin zona, como se guarda en la base."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _cargar_pedido(pedido_id):
    """Bloquea y devuelve el pedido, o lanza 404 si no existe.

    No valida el estado: cada operación decide qué estados acepta.
    """
    pedido = Request.por_id_bloqueado(pedido_id)
    if pedido is None:
        raise PedidoNoEncontradoError()
    return pedido


def _hay_entregas(pedido):
    """Indica si alguna comida autorizada de este pedido ya fue entregada."""
    if pedido.autorizacion is None:
        return False
    return any(d.entrega_detalle is not None for d in pedido.autorizacion.detalles)


def _exigir_resoluble(pedido):
    """Reglas comunes a autorizar, corregir y rechazar (409 si no se cumplen)."""
    nombre = pedido.estado_pedido.nombre
    if nombre == ESTADO_RECHAZADO:
        raise ConflictoAutorizacionError(
            "El pedido fue rechazado y no puede modificarse."
        )
    if es_dia_anterior(pedido.fecha):
        raise ConflictoAutorizacionError(
            "No se pueden resolver pedidos de días anteriores."
        )
    if nombre == ESTADO_AUTORIZADO and _hay_entregas(pedido):
        raise ConflictoAutorizacionError(
            "Ya se entregaron comidas de este pedido y no puede modificarse."
        )


def _exigir_version(pedido, version_enviada):
    """Rechaza la operación si el pedido cambió después de que se abrió."""
    if pedido.fecha_modificacion != version_enviada:
        raise ConflictoAutorizacionError(
            "El pedido fue modificado después de abrirlo. "
            "Revisá la versión actual antes de continuar."
        )


def resolver_pedido(actor, pedido_id, decisiones, version):
    """Autoriza un pedido o corrige su autorización. Todo o nada."""
    _exigir_permiso(actor, PERMISO_AUTORIZAR)
    pedido = _cargar_pedido(pedido_id)
    _exigir_resoluble(pedido)
    _exigir_version(pedido, version)
    ids_pedido = {detalle.id for detalle in pedido.detalles}
    ajenas = sorted(set(decisiones) - ids_pedido)
    if ajenas:
        raise AutorizacionDatosError(
            "Hay solicitudes que no pertenecen al pedido.", {"detalle_ids": ajenas})
    faltantes = sorted(ids_pedido - set(decisiones))
    if faltantes:
        raise AutorizacionDatosError(
            "Faltan decisiones para solicitudes del pedido.", {"detalle_ids": faltantes})
    try:
        with transaccion():
            if pedido.esta_pendiente:
                Authorization.registrar_autorizacion(
                    pedido, actor.id, decisiones, _estado(RequestState.AUTORIZADO).id)
                cantidad = sum(decisiones.values())
                registrar_operacion(
                    actor.id, "pedido", pedido.id, "autorizar",
                    {"autorizadas": cantidad,
                     "no_autorizadas": len(decisiones) - cantidad})
            else:
                autorizacion = Authorization.por_pedido_id(pedido.id)
                cambios = autorizacion.corregir(
                    pedido, actor.id, decisiones, _ahora())
                for cambio in cambios:
                    registrar_operacion(
                        actor.id, "solicitud", cambio["detalle_id"],
                        "corregir_autorizacion",
                        {"pedido_id": pedido.id,
                         "anterior": cambio["anterior"], "nuevo": cambio["nuevo"]})
    except IntegrityError as exc:
        raise PedidoYaResueltoError("El pedido ya fue resuelto.") from exc
    return Request.find_by_id(pedido_id)


def rechazar_pedido(actor, pedido_id, motivo):
    """Rechaza un pedido pendiente (Confirmado). El motivo ya viene validado."""
    _exigir_permiso(actor, PERMISO_RECHAZAR)
    pedido = _cargar_pedido(pedido_id)
    _exigir_resoluble(pedido)
    if pedido.estado_pedido.nombre == RequestState.AUTORIZADO:
        raise ConflictoAutorizacionError(
            "El pedido ya está autorizado. Para dejarlo sin efecto, corregí "
            "su autorización marcando las solicitudes como no autorizadas.")
    estado_rech = _estado(RequestState.RECHAZADO)
    try:
        with transaccion():
            Authorization.registrar_rechazo(pedido, actor.id, motivo, estado_rech.id)
            registrar_operacion(actor.id, "pedido", pedido.id, "rechazar", {"motivo": motivo})
    except IntegrityError as exc:
        raise PedidoYaResueltoError("El pedido ya fue resuelto.") from exc
    return Request.find_by_id(pedido_id)


def calendario_de_fechas(filtros):
    """Fechas con pedidos del rango, "hoy" del servidor y fechas vecinas del rango."""
    desde, hasta = filtros["fecha_desde"], filtros["fecha_hasta"]
    # Hay a lo sumo una fila por día: pedir tantas filas como días trae todo el rango.
    dias = (hasta - desde).days + 1
    filas, total = fechas_con_pedidos(filtros, 1, dias)
    anterior, siguiente = Request.fechas_vecinas_para_autorizacion(
        filtros, desde, hasta
    )
    return {
        "filas": filas, "total": total, "hoy": fecha_actual(),
        "anterior": anterior, "siguiente": siguiente,
    }

def resolver_por_pagina(solicitado):
    """Tamaño de página: el pedido, o el ajuste del sistema, con tope de 25."""
    if solicitado:
        return solicitado
    config = Configuration.obtener()
    base = config.items_por_pagina if config is not None else POR_PAGINA_MAXIMO
    return min(base, POR_PAGINA_MAXIMO)