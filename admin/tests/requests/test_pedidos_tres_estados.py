"""Verifica que el circuito de pedidos soporta los tres estados posibles
(Confirmado, Autorizado, Rechazado), con su autorización, entrega y
auditoría correspondientes.

La base se elige con la variable de entorno TEST_DATABASE_URL
(por defecto SQLite en memoria). Al terminar, el test limpia sus
tablas para poder repetirse sobre la misma base.
"""

import os
from datetime import date, timedelta

from flask import Flask

from app.extensions import db
from app.database import models
from app.services.audit import registrar_operacion


def make_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
        "TEST_DATABASE_URL", "sqlite:///:memory:"
    )
    db.init_app(app)
    return app


def test_pedidos_en_los_tres_estados():
    app = make_app()
    with app.app_context():
        db.create_all()
        try:
            # --- Datos base ---
            sector = models.Sector(id=1, nombre="Alimentacion")
            rol = models.Role(id=1, nombre="Administrador")
            tipo_personal = models.StaffType(id=1, nombre="Personal Fijo")
            general = models.MenuType(id=1, nombre="General")
            db.session.add_all([sector, rol, tipo_personal, general])
            db.session.flush()

            # User ya no acepta id ni password_hash: recibe password en texto
            # plano y la hashea el propio constructor.
            usuario = models.User(
                email="admin@test.com", nombre="Admin", apellido="Test",
                dni="00000000", password="clave-de-prueba", rol_id=rol.id,
            )
            db.session.add(usuario)
            db.session.flush()

            persona1 = models.Staff(id=1, dni="10000001",
                                    nombre="Ana", apellido="Gomez",
                                    tipo_personal_id=tipo_personal.id,
                                    tipo_menu_id=general.id)
            persona2 = models.Staff(id=2, dni="10000002",
                                    nombre="Luis", apellido="Diaz",
                                    tipo_personal_id=tipo_personal.id,
                                    tipo_menu_id=general.id)
            persona3 = models.Staff(id=3, dni="10000003",
                                    nombre="Rosa", apellido="Paz",
                                    tipo_personal_id=tipo_personal.id,
                                    tipo_menu_id=general.id)
            db.session.add_all([persona1, persona2, persona3])
            db.session.flush()

            almuerzo = models.FoodType(id=1, nombre="Almuerzo")
            cena = models.FoodType(id=2, nombre="Cena")
            vegetariano = models.MenuType(id=2, nombre="Vegetariano")
            celiaco = models.MenuType(id=3, nombre="Celiaco")
            regular = models.RequestCondition(id=1, nombre="Regular")
            confirmado = models.RequestState(id=1, nombre="Confirmado")
            autorizado = models.RequestState(id=2, nombre="Autorizado")
            rechazado = models.RequestState(id=3, nombre="Rechazado")
            db.session.add_all([
                almuerzo, cena, vegetariano, celiaco,
                regular, confirmado, autorizado, rechazado,
            ])
            db.session.flush()

            cupo = models.Quota(sector_id=sector.id,
                                tipo_comida_id=almuerzo.id, cantidad=2)
            db.session.add(cupo)
            db.session.flush()

            # --- Pedido 1: Confirmado ---
            pedido_confirmado = models.Request(
                fecha=date.today(), sector_id=sector.id,
                estado_pedido_id=confirmado.id, creado_por_id=usuario.id,
            )
            db.session.add(pedido_confirmado)
            db.session.flush()

            db.session.add(models.RequestDetail(
                pedido_id=pedido_confirmado.id, tipo_comida_id=almuerzo.id,
                persona_id=persona1.id, tipo_menu_id=general.id, condicion_id=regular.id,
            ))
            registrar_operacion(usuario.id, "pedido",
                                pedido_confirmado.id, "crear")

            # --- Pedido 2: Autorizado, con entrega ---
            pedido_autorizado = models.Request(
                fecha=date.today() - timedelta(days=1), sector_id=sector.id,
                estado_pedido_id=autorizado.id, creado_por_id=usuario.id,
            )
            db.session.add(pedido_autorizado)
            db.session.flush()

            detalle = models.RequestDetail(
                pedido_id=pedido_autorizado.id, tipo_comida_id=almuerzo.id,
                persona_id=persona2.id, tipo_menu_id=vegetariano.id, condicion_id=regular.id,
            )
            db.session.add(detalle)
            db.session.flush()

            autorizacion = models.Authorization(
                pedido_id=pedido_autorizado.id, usuario_id=usuario.id)
            db.session.add(autorizacion)
            db.session.flush()
            registrar_operacion(usuario.id, "pedido",
                                pedido_autorizado.id, "autorizar")

            autorizacion_detalle = models.AuthorizationDetail(
                autorizacion_id=autorizacion.id, pedido_detalle_id=detalle.id, autorizada=True,
            )
            db.session.add(autorizacion_detalle)
            db.session.flush()

            entrega = models.Delivery(
                usuario_id=usuario.id, responsable_id=persona2.id)
            db.session.add(entrega)
            db.session.flush()

            db.session.add(models.DeliveryDetail(
                entrega_id=entrega.id, autorizacion_detalle_id=autorizacion_detalle.id,
                tipo_menu_id=vegetariano.id,
            ))
            registrar_operacion(usuario.id, "entrega", entrega.id, "entregar")

            # --- Pedido 3: Rechazado ---
            pedido_rechazado = models.Request(
                fecha=date.today() - timedelta(days=2), sector_id=sector.id,
                estado_pedido_id=rechazado.id, creado_por_id=usuario.id,
            )
            db.session.add(pedido_rechazado)
            db.session.flush()

            db.session.add(models.RequestDetail(
                pedido_id=pedido_rechazado.id, tipo_comida_id=cena.id,
                persona_id=persona3.id, tipo_menu_id=celiaco.id, condicion_id=regular.id,
            ))
            db.session.add(models.Authorization(
                pedido_id=pedido_rechazado.id, usuario_id=usuario.id,
                motivo_rechazo="Sector sin personal habilitado ese día",
            ))
            registrar_operacion(usuario.id, "pedido",
                                pedido_rechazado.id, "rechazar")

            db.session.commit()

            # --- Verificaciones ---
            assert models.Request.query.count() == 3, "Deberían existir 3 pedidos"

            estados_presentes = {
                p.estado_pedido.nombre for p in models.Request.query.all()
            }
            assert estados_presentes == {"Confirmado", "Autorizado", "Rechazado"}, (
                f"Faltan estados: se encontraron {estados_presentes}"
            )

            assert models.Delivery.query.count() == 1, "Debería existir 1 entrega"
            assert models.OperationHistory.query.count() == 4, (
                "Deberían existir 4 registros de auditoría (crear, autorizar, entregar, rechazar)"
            )
        finally:
            db.session.remove()
            db.drop_all()


if __name__ == "__main__":
    test_pedidos_en_los_tres_estados()
