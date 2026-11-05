"""Servicio de autorización y rechazo de pedidos (Servicio de Alimentación).

Un pedido en estado Confirmado está pendiente. Resolverlo agrega filas
(``Authorization`` y ``AuthorizationDetail``) y cambia solo su estado:
las solicitudes originales (``RequestDetail``) nunca se modifican.
"""
from sqlalchemy.exc import IntegrityError
from app.database.models import Authorization, AuthorizationDetail, Request
from app.database.models.catalogues import RequestState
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
    """Lista solo las fechas que tienen pedidos, con el conteo por estado.

    Devuelve ``(items, total)`` ya recortado a la página pedida.
    """
    return Request.fechas_con_pedidos_para_autorizacion(
        filtros, pagina, por_pagina
    )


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


def _pedido_pendiente(pedido_id):
    """Bloquea y devuelve el pedido si existe y sigue Confirmado (404 / 409)."""
    pedido = Request.por_id_bloqueado(pedido_id)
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
    estado_aut = _estado(ESTADO_AUTORIZADO)
    try:
        Authorization.registrar_autorizacion(
            pedido, actor.id, decisiones, estado_aut.id
        )
    except IntegrityError:
        raise PedidoYaResueltoError("El pedido ya fue resuelto.")
    return Request.find_by_id(pedido_id)


def rechazar_pedido(actor, pedido_id, motivo=None):
    """Rechaza un pedido completo, con motivo opcional. Devuelve el pedido."""
    _exigir_permiso(actor, PERMISO_RECHAZAR)
    pedido = _pedido_pendiente(pedido_id)
    motivo, error = validar_motivo(motivo)
    if error:
        raise AutorizacionDatosError("Solicitud inválida", [error])
    estado_rech = _estado(ESTADO_RECHAZADO)
    try:
        Authorization.registrar_rechazo(
            pedido, actor.id, motivo, estado_rech.id
        )
    except IntegrityError:
        raise PedidoYaResueltoError("El pedido ya fue resuelto.")
    return Request.find_by_id(pedido_id)
