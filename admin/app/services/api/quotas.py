"""Cupos de comensales por sector y tipo de comida.

Consultas de solo lectura y creación y modificación con auditoría en
la misma transacción. Las reglas que dependen de la base (sector
activo, combinación duplicada y cantidad mínima frente a lo ya
entregado) se informan con ErrorCupo. Los cupos no son retroactivos:
crear o modificar un cupo nunca toca pedidos, solicitudes, sus
condiciones Regular o Excepción, ni entregas.
"""
from datetime import date

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.database.models import (
    AuthorizationDetail,
    DeliveryDetail,
    FoodType,
    Quota,
    Request,
    RequestCondition,
    RequestDetail,
    Sector,
)
from app.extensions import db
from app.services.audit import registrar_operacion

CONDICION_REGULAR = "Regular"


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
    return db.session.scalar(
        db.select(Quota).where(
            Quota.sector_id == sector_id,
            Quota.tipo_comida_id == tipo_comida_id,
        )
    )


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
    filas = db.session.execute(
        db.select(Quota.tipo_comida_id, Quota.cantidad).where(
            Quota.sector_id == sector_id
        )
    ).all()
    return {tipo_comida_id: cantidad for tipo_comida_id, cantidad in filas}


def consulta_cupos(sector_id=None, tipo_comida_id=None):
    """Arma la consulta de cupos con filtros opcionales, ordenada para el listado.

    Recibe el id del sector y el id del tipo de comida (ambos opcionales).
    Devuelve el select sin ejecutar para que el controlador lo pagine. El
    orden es por nombre del sector y luego por tipo de comida.
    """
    consulta = (
        db.select(Quota)
        .join(Sector, Quota.sector_id == Sector.id)
        .order_by(Sector.nombre, Quota.tipo_comida_id)
    )
    if sector_id is not None:
        consulta = consulta.where(Quota.sector_id == sector_id)
    if tipo_comida_id is not None:
        consulta = consulta.where(Quota.tipo_comida_id == tipo_comida_id)
    return consulta


def obtener_cupo_por_id(quota_id):
    """Devuelve el cupo con ese id, o None si no existe."""
    return db.session.get(Quota, quota_id)


def resolver_tipo_comida(nombre):
    """Devuelve el tipo de comida con ese nombre, o None si no existe.

    La comparación ignora mayúsculas y espacios externos para que el
    nombre canónico que devuelve la validación siempre se encuentre.
    """
    if not isinstance(nombre, str):
        return None
    return db.session.scalar(
        db.select(FoodType).where(
            db.func.lower(FoodType.nombre) == nombre.strip().lower()
        )
    )


def _exigir_sector_activo(sector_id):
    """Devuelve el sector si existe y está activo."""
    sector = db.session.get(Sector, sector_id)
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
    consulta = db.select(Quota.id).where(
        Quota.sector_id == sector_id,
        Quota.tipo_comida_id == tipo_comida_id,
    )
    if excluir_id is not None:
        consulta = consulta.where(Quota.id != excluir_id)
    if db.session.scalar(consulta) is not None:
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
    return int(db.session.scalar(
        db.select(func.count(DeliveryDetail.id))
        .join(
            AuthorizationDetail,
            DeliveryDetail.autorizacion_detalle_id == AuthorizationDetail.id,
        )
        .join(
            RequestDetail,
            AuthorizationDetail.pedido_detalle_id == RequestDetail.id,
        )
        .join(
            RequestCondition,
            RequestDetail.condicion_id == RequestCondition.id,
        )
        .join(Request, RequestDetail.pedido_id == Request.id)
        .where(
            RequestDetail.tipo_comida_id == tipo_comida_id,
            RequestCondition.nombre == CONDICION_REGULAR,
            Request.sector_id == sector_id,
            Request.fecha == date.today(),
        )
    ) or 0)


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
