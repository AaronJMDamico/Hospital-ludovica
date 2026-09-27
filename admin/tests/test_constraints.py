"""Verifica que las restricciones de integridad (UK y CHECK) del
circuito de pedidos realmente impiden datos inválidos."""

from flask import Flask
from sqlalchemy.exc import IntegrityError
from app.database.extensions import db
from app.database import models


def make_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    db.init_app(app)
    return app


def test_cupo_cantidad_debe_ser_positiva():
    """El CHECK cantidad > 0 debe rechazar cupos con cantidad 0 o negativa."""
    app = make_app()
    with app.app_context():
        db.create_all()

        db.session.add(models.Sector(id=1))
        db.session.add(models.TipoComida(id=1, nombre="Almuerzo"))
        db.session.flush()

        db.session.add(models.Cupo(sector_id=1, tipo_comida_id=1, cantidad=0))
        try:
            db.session.commit()
            print("FALLO: se permitió un cupo con cantidad=0")
        except IntegrityError:
            db.session.rollback()
            print("OK: cupo con cantidad=0 fue rechazado")


def test_cupo_unico_por_sector_y_comida():
    """La UK (sector_id, tipo_comida_id) debe impedir dos cupos vigentes
    para la misma combinación."""
    app = make_app()
    with app.app_context():
        db.create_all()

        db.session.add(models.Sector(id=1))
        db.session.add(models.TipoComida(id=1, nombre="Almuerzo"))
        db.session.flush()

        db.session.add(models.Cupo(sector_id=1, tipo_comida_id=1, cantidad=10))
        db.session.commit()

        db.session.add(models.Cupo(sector_id=1, tipo_comida_id=1, cantidad=5))
        try:
            db.session.commit()
            print("FALLO: se permitió un cupo duplicado")
        except IntegrityError:
            db.session.rollback()
            print("OK: cupo duplicado fue rechazado")


if __name__ == "__main__":
    test_cupo_cantidad_debe_ser_positiva()
    test_cupo_unico_por_sector_y_comida()
