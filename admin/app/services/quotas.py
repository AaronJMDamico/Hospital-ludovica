"""Consulta de cupos de comensales por sector y tipo de comida.

Funciones de solo lectura: no modifican la base, no hacen commit y no
validan permisos ni alcance por sector. 
Tampoco filtran por sector activo: el cupo de un sector
inactivo debe poder consultarse por trazabilidad histórica. Quien
consume este dato es el módulo de pedidos.
"""
from app.database.models import Quota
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
