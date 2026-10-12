"""Verifica que las restricciones de integridad (UK y CHECK) del
circuito de pedidos realmente impiden datos inválidos."""

from flask import Flask
import os
import pytest
from sqlalchemy.exc import IntegrityError
from datetime import date
from app.extensions import db
from app.database import models


def make_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
        "TEST_DATABASE_URL", "sqlite:///:memory:"
    )
    db.init_app(app)
    return app


def test_cupo_cantidad_debe_ser_positiva():
    """El CHECK cantidad > 0 debe rechazar cupos con cantidad 0 o negativa."""
    app = make_app()
    with app.app_context():
        db.create_all()
        try:
            db.session.add(models.Sector(id=1, nombre="Sector de prueba"))
            db.session.add(models.FoodType(id=1, nombre="Almuerzo"))
            db.session.flush()

            db.session.add(models.Quota(sector_id=1, tipo_comida_id=1, cantidad=0))
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
        finally:
            db.session.remove()
            db.drop_all()


def test_cupo_unico_por_sector_y_comida():
    """La UK (sector_id, tipo_comida_id) debe impedir dos cupos vigentes
    para la misma combinación."""
    app = make_app()
    with app.app_context():
        db.create_all()
        try:
            db.session.add(models.Sector(id=1, nombre="Sector de prueba"))
            db.session.add(models.FoodType(id=1, nombre="Almuerzo"))
            db.session.flush()

            db.session.add(models.Quota(
                sector_id=1, tipo_comida_id=1, cantidad=10))
            db.session.commit()

            db.session.add(models.Quota(sector_id=1, tipo_comida_id=1, cantidad=5))
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
        finally:
            db.session.remove()
            db.drop_all()


def test_no_se_puede_entregar_la_misma_comida_dos_veces():
    app = make_app()
    with app.app_context():
        db.create_all()
        try:
            sector = models.Sector(nombre="Sector de prueba")
            rol = models.Role(nombre="Test")
            db.session.add_all([sector, rol])
            db.session.flush()

            usuario = models.User(
                email="test@test.com", nombre="Test", apellido="User",
                dni="99999999", password="clave-de-prueba", rol_id=rol.id,
            )
            db.session.add(usuario)
            db.session.flush()

            tipo_personal = models.StaffType(nombre="Personal Fijo")
            tipo_menu = models.MenuType(nombre="General")
            tipo_comida = models.FoodType(nombre="Almuerzo")
            estado = models.RequestState(nombre="Confirmado")
            condicion = models.RequestCondition(nombre="Regular")
            db.session.add_all(
                [tipo_personal, tipo_menu, tipo_comida, estado, condicion])
            db.session.flush()

            personal = models.Staff(
                dni="99999999", nombre="Test", apellido="Staff",
                tipo_personal_id=tipo_personal.id, tipo_menu_id=tipo_menu.id,
            )
            db.session.add(personal)
            db.session.flush()

            pedido = models.Request(
                fecha=date(2026, 1, 1), sector_id=sector.id,
                estado_pedido_id=estado.id, creado_por_id=usuario.id
            )
            db.session.add(pedido)
            db.session.flush()

            detalle = models.RequestDetail(
                pedido_id=pedido.id, tipo_comida_id=tipo_comida.id, persona_id=personal.id,
                tipo_menu_id=tipo_menu.id, condicion_id=condicion.id,
            )
            db.session.add(detalle)
            db.session.flush()

            autorizacion = models.Authorization(
                pedido_id=pedido.id, usuario_id=usuario.id)
            db.session.add(autorizacion)
            db.session.flush()

            autorizacion_detalle = models.AuthorizationDetail(
                autorizacion_id=autorizacion.id, pedido_detalle_id=detalle.id,
                autorizada=True,
            )
            db.session.add(autorizacion_detalle)
            db.session.flush()

            entrega = models.Delivery(
                usuario_id=usuario.id, responsable_id=personal.id)
            db.session.add(entrega)
            db.session.flush()

            db.session.add(models.DeliveryDetail(
                entrega_id=entrega.id,
                autorizacion_detalle_id=autorizacion_detalle.id,
                tipo_menu_id=tipo_menu.id,
            ))
            db.session.commit()

            # Segunda entrega de la misma comida autorizada: debe fallar
            db.session.add(models.DeliveryDetail(
                entrega_id=entrega.id,
                autorizacion_detalle_id=autorizacion_detalle.id,
                tipo_menu_id=tipo_menu.id,
            ))
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
        finally:
            db.session.remove()
            db.drop_all()


if __name__ == "__main__":
    test_cupo_cantidad_debe_ser_positiva()
    test_cupo_unico_por_sector_y_comida()
    test_no_se_puede_entregar_la_misma_comida_dos_veces()
