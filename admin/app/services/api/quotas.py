"""Consultas de solo lectura de cupos por sector y tipo de comida."""

from app.database.models import FoodType, Quota, Sector
from app.extensions import db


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
