"""Consulta de cupos de comensales por sector y tipo de comida.

Funciones de solo lectura: no modifican la base, no hacen commit y no
validan permisos ni alcance por sector. 
Tampoco filtran por sector activo: el cupo de un sector
inactivo debe poder consultarse por trazabilidad histórica. Quien
consume este dato es el módulo de pedidos.
"""
from app.database.models import Quota, Sector
from app.database.models.catalogues import FoodType
from app.extensions import db
from app.services.audit import registrar_operacion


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


def _guardar(actor, entidad_id, accion, detalle):
    """Registra la auditoría y confirma, con rollback ante cualquier error."""
    try:
        registrar_operacion(actor.id, "cupo", entidad_id, accion, detalle)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


def crear_cupo(actor, sector_id, tipo_comida_id, cantidad):
    """Crea un cupo y registra la operación en la misma transacción.

    Recibe el usuario que actúa y los valores ya validados. Hace commit
    y ante cualquier excepción hace rollback y la relanza.
    """
    cupo = Quota(
        sector_id=sector_id, tipo_comida_id=tipo_comida_id, cantidad=cantidad
    )
    db.session.add(cupo)
    db.session.flush()
    _guardar(
        actor,
        cupo.id,
        "crear",
        {
            "sector_id": sector_id,
            "tipo_comida_id": tipo_comida_id,
            "cantidad": cantidad,
        },
    )
    return cupo


def modificar_cupo(actor, cupo, sector_id, tipo_comida_id, cantidad):
    """Reemplaza sector, comida y cantidad de un cupo y audita los cambios.

    Recibe el usuario que actúa, el cupo existente y los valores ya
    validados. Si nada cambió devuelve el cupo sin escribir. Hace commit
    y ante cualquier excepción hace rollback y la relanza.
    """
    cambios = {}
    if cupo.sector_id != sector_id:
        cambios["sector_id"] = {"anterior": cupo.sector_id, "nuevo": sector_id}
        cupo.sector_id = sector_id
    if cupo.tipo_comida_id != tipo_comida_id:
        cambios["tipo_comida_id"] = {
            "anterior": cupo.tipo_comida_id,
            "nuevo": tipo_comida_id,
        }
        cupo.tipo_comida_id = tipo_comida_id
    if cupo.cantidad != cantidad:
        cambios["cantidad"] = {"anterior": cupo.cantidad, "nuevo": cantidad}
        cupo.cantidad = cantidad
    if not cambios:
        return cupo
    _guardar(actor, cupo.id, "actualizar", cambios)
    return cupo
