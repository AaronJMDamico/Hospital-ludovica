"""Cupos de comensales por sector y tipo de comida.

Consultas de solo lectura y creación y modificación con auditoría en
la misma transacción. Las reglas que dependen de la base (sector
activo, combinación duplicada y cantidad mínima frente a lo ya
entregado) se informan con ErrorCupo. Los cupos no son retroactivos:
crear o modificar un cupo nunca toca pedidos, solicitudes, sus
condiciones Regular o Excepción, ni entregas.
"""
from sqlalchemy.exc import IntegrityError

from app.database.models import (
    FoodType,
    Quota,
    Sector,
)




class ErrorCupo(Exception):
    """Error de negocio de cupos con el código HTTP y detalles de respuesta."""

    def __init__(self, codigo, mensaje, detalles=None):
        """Inicializa el error de cupo con código HTTP, mensaje y detalles."""
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def obtener_cupo(sector_id, tipo_comida_id):
    """Devuelve el cupo de un sector para un tipo de comida.

    Recibe los ids del sector y del tipo de comida. Devuelve la
    instancia de Quota correspondiente, o None si esa combinación
    no tiene cupo definido.
    """
    return Quota.por_sector_y_comida(sector_id, tipo_comida_id)


def cantidad_de_cupo(sector_id, tipo_comida_id):
    """Devuelve la cantidad de comensales del cupo.

    Recibe los ids del sector y del tipo de comida. Devuelve la
    cantidad como entero, o 0 si no hay cupo definido.
    """
    cupo = obtener_cupo(sector_id, tipo_comida_id)
    if cupo is None:
        return 0
    return cupo.cantidad


def cupos_de_sector(sector_id):
    """Devuelve los cupos de un sector indexados por tipo de comida.

    Recibe el id del sector. Devuelve un dict que asocia cada
    tipo_comida_id con su cantidad, con un elemento por cada comida
    que tenga cupo en ese sector. Si el sector no tiene cupos o no
    existe, devuelve un dict vacío.
    """
    return Quota.cantidades_por_sector(sector_id)


def consulta_cupos(sector_id=None, comida=None):
    """Arma la consulta de cupos con filtros opcionales, ordenada para el listado.

    Recibe el id del sector y el nombre del tipo de comida (ambos
    opcionales). Si el nombre no coincide con ningún tipo, devuelve una
    consulta vacía. Devuelve el select sin ejecutar para que el
    controlador lo pagine. El orden es por nombre del sector y luego por
    tipo de comida.
    """
    tipo_comida_id = None
    if comida is not None:
        tipo = FoodType.por_nombre(comida)
        if tipo is None:
            return Quota.consulta_vacia()
        tipo_comida_id = tipo.id
    return Quota.consulta(sector_id=sector_id, tipo_comida_id=tipo_comida_id)


def obtener_cupo_por_id(quota_id):
    """Devuelve el cupo con ese id, o None si no existe."""
    return Quota.find_by_id(quota_id)


def resolver_tipo_comida(nombre):
    """Devuelve el tipo de comida con ese nombre, o None si no existe.

    La comparación ignora mayúsculas y espacios externos para que el
    nombre canónico que devuelve la validación siempre se encuentre.
    """
    return FoodType.por_nombre(nombre)


def _exigir_sector_activo(sector_id):
    """Devuelve el sector si existe y está activo."""
    sector = Sector.find_by_id(sector_id)
    if sector is None:
        raise ErrorCupo(
            400,
            "El sector indicado no existe.",
            {"sector": "El sector indicado no existe."},
        )
    if not sector.activo:
        raise ErrorCupo(
            400,
            "El sector indicado no está activo.",
            {"sector": "El sector indicado no está activo."},
        )
    return sector

def _exigir_sector_admite_cupos(sector_id):
    """Devuelve el sector si está activo y admite cupos (no es Residentes)."""
    sector = _exigir_sector_activo(sector_id)
    if sector.es_residentes:
        raise ErrorCupo(
            400,
            "El sector Residentes no admite cupos.",
            {"sector": "El sector Residentes no admite cupos."},
        )
    return sector

def _exigir_combinacion_libre(sector_id, tipo_comida_id, excluir_id=None):
    """Rechaza la combinación si otro cupo ya la usa."""
    if Quota.existe_combinacion(sector_id, tipo_comida_id, excluir_id=excluir_id):
        raise ErrorCupo(409, "Ya existe un cupo para ese sector y esa comida.")


def crear_cupo(actor, sector_id, tipo_comida_id, cantidad):
    """Crea un cupo con auditoría en la misma transacción."""
    _exigir_cantidad_positiva(cantidad)
    _exigir_sector_admite_cupos(sector_id)
    _exigir_combinacion_libre(sector_id, tipo_comida_id)
    try:
        cupo = Quota.crear_con_auditoria(
            actor.id, sector_id, tipo_comida_id, cantidad
        )
    except IntegrityError as exc:
        raise ErrorCupo(
            409, "Ya existe un cupo para ese sector y esa comida."
        ) from exc
    return cupo


def actualizar_cupo(actor, cupo, sector_id, tipo_comida_id, cantidad):
    """Reemplaza los valores de un cupo sin tocar pedidos ni entregas.

    Orden de validaciones, de acuerdo con la consigna (Etapa 2):
      - 400 si la cantidad no es mayor que cero.
      - 400 si el sector no existe, está inactivo o no admite cupos.
      - 404 (cupo inexistente) lo resuelve el controlador antes de llegar acá.
      - 409 si otro cupo ya usa ese sector y tipo de comida.

    No hay validación contra lo ya entregado: la modificación solo se aplica
    a los pedidos que se registren después del cambio, así que no afecta
    pedidos ni entregas existentes.
    """
    _exigir_cantidad_positiva(cantidad)
    _exigir_sector_admite_cupos(sector_id)
    _exigir_combinacion_libre(sector_id, tipo_comida_id, excluir_id=cupo.id)
    try:
        cupo.actualizar_con_auditoria(
            actor.id, sector_id, tipo_comida_id, cantidad
        )
    except IntegrityError as exc:
        # Carrera entre dos requests: la restricción uq_cupo_sector_comida
        # rechaza el duplicado aunque la comprobación previa haya pasado.
        raise ErrorCupo(
            409, "Ya existe un cupo para ese sector y esa comida."
        ) from exc
    return cupo


def actualizar_cupo(actor, cupo, sector_id, tipo_comida_id, cantidad):
    """Reemplaza los valores de un cupo sin tocar pedidos ni entregas.

    Orden de validaciones, de acuerdo con la consigna (Etapa 2):
      - 400 si la cantidad no es mayor que cero.
      - 400 si el sector no existe o está inactivo.
      - 404 (cupo inexistente) lo resuelve el controlador antes de llegar acá.
      - 409 si otro cupo ya usa ese sector y tipo de comida.

    No hay validación contra lo ya entregado: la modificación solo se aplica
    a los pedidos que se registren después del cambio, así que no afecta
    pedidos ni entregas existentes.
    """
    _exigir_cantidad_positiva(cantidad)
    _exigir_sector_activo(sector_id)
    _exigir_combinacion_libre(sector_id, tipo_comida_id, excluir_id=cupo.id)
    try:
        cupo.actualizar_con_auditoria(
            actor.id, sector_id, tipo_comida_id, cantidad
        )
    except IntegrityError as exc:
        # Carrera entre dos requests: la restricción uq_cupo_sector_comida
        # rechaza el duplicado aunque la comprobación previa haya pasado.
        raise ErrorCupo(
            409, "Ya existe un cupo para ese sector y esa comida."
        ) from exc
    return cupo

def _exigir_cantidad_positiva(cantidad):
    """Rechaza cantidades que no sean enteros mayores que cero (400).

    Se excluyen ``bool`` (en Python ``True`` es ``int``) y ``None``.
    La misma regla existe en ``validar_cupo`` para el endpoint; acá queda
    también para que el servicio no dependa de quien lo llame.
    """
    if (
        cantidad is None
        or isinstance(cantidad, bool)
        or not isinstance(cantidad, int)
        or cantidad <= 0
    ):
        raise ErrorCupo(
            400,
            "La cantidad debe ser un entero mayor que cero.",
            {"cantidad": "La cantidad debe ser un entero mayor que cero."},
        )