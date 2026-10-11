"""Funciones auxiliares compartidas por los tests de cupos."""
from app.database.models import FoodType, Quota
from app.extensions import db


def comida_id(app, nombre):
    """Devuelve el id del tipo de comida con ese nombre (ya cargado por los seeds)."""
    with app.app_context():
        return db.session.scalar(
            db.select(FoodType.id).where(FoodType.nombre == nombre)
        )


def crear_cupo(app, sector_id, comida, cantidad):
    """Crea un cupo directamente en la base y devuelve su id."""
    tipo_comida_id = comida_id(app, comida)
    with app.app_context():
        cupo = Quota(
            sector_id=sector_id,
            tipo_comida_id=tipo_comida_id,
            cantidad=cantidad,
        )
        db.session.add(cupo)
        db.session.commit()
        return cupo.id


def cambiar_cantidad_cupo(app, cupo_id, cantidad):
    """Cambia la cantidad de un cupo directamente en la base."""
    with app.app_context():
        db.session.get(Quota, cupo_id).cantidad = cantidad
        db.session.commit()