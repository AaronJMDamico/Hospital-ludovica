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
from app.extensions import db
from app.services.audit import registrar_operacion


class ErrorCupo(Exception):
    """Error de negocio de cupos con el código HTTP y detalles de respuesta."""

    def __init__(self, codigo, mensaje, detalles=None):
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


def _exigir_combinacion_libre(sector_id, tipo_comida_id, excluir_id=None):
    """Rechaza la combinación si otro cupo ya la usa."""
    if Quota.existe_combinacion(sector_id, tipo_comida_id, excluir_id=excluir_id):
        raise ErrorCupo(409, "Ya existe un cupo para ese sector y esa comida.")


def entregadas_hoy(sector_id, tipo_comida_id):
    """Cuenta las comidas Regulares entregadas hoy para un sector y comida.

    Se cuentan los detalles de entrega cuya solicitud es de ese tipo de
    comida con condición Regular y cuyo pedido es de ese sector con
    fecha de hoy. La entrega no guarda sector ni una fecha con
    significado de día local (su fecha y hora está en UTC sin zona),
    así que el período se toma de la fecha del pedido, que es el día
    al que pertenece la comida.
    """
    return Quota.entregadas_hoy(sector_id, tipo_comida_id)


def crear_cupo(actor, sector_id, tipo_comida_id, cantidad):
    """Crea un cupo con auditoría en la misma transacción."""
    _exigir_sector_activo(sector_id)
    _exigir_combinacion_libre(sector_id, tipo_comida_id)
    try:
        cupo = Quota(
            sector_id=sector_id,
            tipo_comida_id=tipo_comida_id,
            cantidad=cantidad,
        )
        db.session.add(cupo)
        db.session.flush()
        registrar_operacion(
            actor.id,
            "cupo",
            cupo.id,
            "crear",
            {
                "sector_id": sector_id,
                "tipo_comida_id": tipo_comida_id,
                "cantidad": cantidad,
            },
        )
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ErrorCupo(
            409, "Ya existe un cupo para ese sector y esa comida."
        ) from exc
    except Exception:
        db.session.rollback()
        raise
    return cupo


def actualizar_cupo(actor, cupo, sector_id, tipo_comida_id, cantidad):
    """Reemplaza los valores de un cupo sin tocar pedidos ni entregas.

    La condición Regular o Excepción de cada solicitud se guarda al
    crearla y no se recalcula por un cambio de cupo. Valida contra la
    combinación resultante: si la nueva cantidad es menor a lo ya
    entregado hoy, rechaza con 400. Un valor igual o mayor se permite.
    """
    _exigir_sector_activo(sector_id)
    _exigir_combinacion_libre(sector_id, tipo_comida_id, excluir_id=cupo.id)
    entregadas = entregadas_hoy(sector_id, tipo_comida_id)
    if cantidad < entregadas:
        raise ErrorCupo(
            400,
            f"La cantidad no puede ser menor que las {entregadas} "
            "comidas ya entregadas hoy.",
            {"cantidad": f"Ya se entregaron {entregadas} comidas hoy "
                         "para ese sector y esa comida."},
        )
    try:
        cupo.sector_id = sector_id
        cupo.tipo_comida_id = tipo_comida_id
        cupo.cantidad = cantidad
        registrar_operacion(
            actor.id,
            "cupo",
            cupo.id,
            "actualizar",
            {
                "sector_id": sector_id,
                "tipo_comida_id": tipo_comida_id,
                "cantidad": cantidad,
            },
        )
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ErrorCupo(
            409, "Ya existe un cupo para ese sector y esa comida."
        ) from exc
    except Exception:
        db.session.rollback()
        raise
    return cupo
