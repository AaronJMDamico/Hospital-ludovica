"""Verifica que las restricciones de integridad (UK y CHECK) del
circuito de pedidos realmente impiden datos inválidos."""

from flask import Flask
from sqlalchemy.exc import IntegrityError
from datetime import date
from app.extensions import db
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

        db.session.add(models.Sector(id=1, nombre="Sector de prueba"))
        db.session.add(models.FoodType(id=1, nombre="Almuerzo"))
        db.session.flush()

        db.session.add(models.Quota(sector_id=1, tipo_comida_id=1, cantidad=0))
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

        db.session.add(models.Sector(id=1, nombre="Sector de prueba"))
        db.session.add(models.FoodType(id=1, nombre="Almuerzo"))
        db.session.flush()

        db.session.add(models.Quota(
            sector_id=1, tipo_comida_id=1, cantidad=10))
        db.session.commit()

        db.session.add(models.Quota(sector_id=1, tipo_comida_id=1, cantidad=5))
        try:
            db.session.commit()
            print("FALLO: se permitió un cupo duplicado")
        except IntegrityError:
            db.session.rollback()
            print("OK: cupo duplicado fue rechazado")


def test_no_se_puede_entregar_la_misma_comida_dos_veces():
    app = make_app()
    with app.app_context():
        db.create_all()

        db.session.add(models.Sector(id=1, nombre="Sector de prueba"))
        db.session.add(models.Role(id=1, nombre="Test"))
        db.session.add(models.User(
            id=1, email="test@test.com", nombre="Test", apellido="User",
            dni="99999999", password_hash="hash", rol_id=1,
        ))
        db.session.add(models.StaffType(id=1, nombre="Personal Fijo"))
        db.session.add(models.Staff(
            id=1, dni="99999999", nombre="Test", apellido="Staff",
            tipo_personal_id=1, tipo_menu_id=1,
        ))
        db.session.add(models.FoodType(id=1, nombre="Almuerzo"))
        db.session.add(models.MenuType(id=1, nombre="General"))
        db.session.add(models.RequestState(id=1, nombre="Confirmado"))
        db.session.add(models.RequestCondition(id=1, nombre="Regular"))
        db.session.flush()

        pedido = models.Request(
            fecha=date(2026, 1, 1), sector_id=1, estado_pedido_id=1, creado_por_id=1
        )
        db.session.add(pedido)
        db.session.flush()

        detalle = models.RequestDetail(
            pedido_id=pedido.id, tipo_comida_id=1, persona_id=1,
            tipo_menu_id=1, condicion_id=1,
        )
        db.session.add(detalle)
        db.session.flush()

        autorizacion = models.Authorization(pedido_id=pedido.id, usuario_id=1)
        db.session.add(autorizacion)
        db.session.flush()

        autorizacion_detalle = models.AuthorizationDetail(
            autorizacion_id=autorizacion.id, pedido_detalle_id=detalle.id,
            autorizada=True,
        )
        db.session.add(autorizacion_detalle)
        db.session.flush()

        entrega = models.Delivery(usuario_id=1, responsable_id=1)
        db.session.add(entrega)
        db.session.flush()

        db.session.add(models.DeliveryDetail(
            entrega_id=entrega.id,
            autorizacion_detalle_id=autorizacion_detalle.id,
            tipo_menu_id=1,
        ))
        db.session.commit()

        # Segunda entrega de la misma comida autorizada: debe fallar
        db.session.add(models.DeliveryDetail(
            entrega_id=entrega.id,
            autorizacion_detalle_id=autorizacion_detalle.id,
            tipo_menu_id=1,
        ))
        try:
            db.session.commit()
            print("FALLO: se permitió entregar la misma comida dos veces")
        except IntegrityError:
            db.session.rollback()
            print("OK: doble entrega fue rechazada")


if __name__ == "__main__":
    test_cupo_cantidad_debe_ser_positiva()
    test_cupo_unico_por_sector_y_comida()
    test_no_se_puede_entregar_la_misma_comida_dos_veces()
