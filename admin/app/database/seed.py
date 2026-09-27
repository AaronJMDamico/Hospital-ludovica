"""Datos de prueba para el circuito de pedidos, autorizaciones y entregas.

NOTA: Usuario, Sector y Personal se crean acá de forma mínima (solo id)
porque sus modelos reales todavía no están implementados por el resto
del equipo (ver app/database/models/stubs.py). Cuando esos modelos se
completen, este seed debe actualizarse para incluir sus campos
obligatorios.
"""

from datetime import date, timedelta
from app.database.extensions import db
from app.database.models import (
    TipoComida, EstadoPedido, CondicionSolicitud, TipoMenu,
    Usuario, Sector, Personal,
    Cupo, Pedido, PedidoDetalle,
    Autorizacion, AutorizacionDetalle,
    Entrega, EntregaDetalle,
)
from app.services.auditoria import registrar_operacion


def seed():
    """Inserta datos de prueba: catálogos, un cupo, y pedidos en los
    tres estados posibles (Confirmado, Autorizado, Rechazado)."""

    # --- Catálogos ---
    comidas = {n: TipoComida(nombre=n)
               for n in ["Desayuno", "Almuerzo", "Merienda", "Cena"]}
    estados = {n: EstadoPedido(nombre=n)
               for n in ["Confirmado", "Autorizado", "Rechazado"]}
    condiciones = {n: CondicionSolicitud(nombre=n) for n in [
        "Regular", "Excepcion"]}
    menus = {n: TipoMenu(nombre=n)
             for n in ["General", "Vegetariano", "Celiaco"]}
    db.session.add_all([*comidas.values(), *estados.values(),
                       *condiciones.values(), *menus.values()])
    db.session.flush()

    # --- Stubs mínimos (solo id) ---
    sector = Sector(id=1)
    usuario = Usuario(id=1)
    persona1, persona2, persona3 = Personal(
        id=1), Personal(id=2), Personal(id=3)
    db.session.add_all([sector, usuario, persona1, persona2, persona3])
    db.session.flush()

    # --- Cupo ---
    cupo = Cupo(cantidad=2, sector_id=sector.id,
                tipo_comida_id=comidas["Almuerzo"].id)
    db.session.add(cupo)
    db.session.flush()

    # --- Pedido 1: Confirmado (recién declarado, sin resolver) ---
    pedido_confirmado = Pedido(
        fecha=date.today(),
        sector_id=sector.id,
        estado_pedido_id=estados["Confirmado"].id,
        creado_por_id=usuario.id,
    )
    db.session.add(pedido_confirmado)
    db.session.flush()

    db.session.add(PedidoDetalle(
        pedido_id=pedido_confirmado.id,
        tipo_comida_id=comidas["Almuerzo"].id,
        persona_id=persona1.id,
        tipo_menu_id=menus["General"].id,
        condicion_id=condiciones["Regular"].id,
    ))
    registrar_operacion(usuario.id, "pedido", pedido_confirmado.id, "crear")

    # --- Pedido 2: Autorizado (con detalle autorizado + entrega registrada) ---
    pedido_autorizado = Pedido(
        fecha=date.today() - timedelta(days=1),
        sector_id=sector.id,
        estado_pedido_id=estados["Autorizado"].id,
        creado_por_id=usuario.id,
    )
    db.session.add(pedido_autorizado)
    db.session.flush()

    detalle_autorizado = PedidoDetalle(
        pedido_id=pedido_autorizado.id,
        tipo_comida_id=comidas["Almuerzo"].id,
        persona_id=persona2.id,
        tipo_menu_id=menus["Vegetariano"].id,
        condicion_id=condiciones["Regular"].id,
    )
    db.session.add(detalle_autorizado)
    db.session.flush()

    autorizacion = Autorizacion(
        pedido_id=pedido_autorizado.id, usuario_id=usuario.id)
    db.session.add(autorizacion)
    db.session.flush()
    registrar_operacion(usuario.id, "pedido",
                        pedido_autorizado.id, "autorizar")

    autorizacion_detalle = AutorizacionDetalle(
        autorizacion_id=autorizacion.id,
        pedido_detalle_id=detalle_autorizado.id,
        autorizada=True,
    )
    db.session.add(autorizacion_detalle)
    db.session.flush()

    entrega = Entrega(usuario_id=usuario.id, responsable_id=persona2.id)
    db.session.add(entrega)
    db.session.flush()

    db.session.add(EntregaDetalle(
        entrega_id=entrega.id,
        autorizacion_detalle_id=autorizacion_detalle.id,
        tipo_menu_id=menus["Vegetariano"].id,
    ))
    registrar_operacion(usuario.id, "entrega", entrega.id, "entregar")

    # --- Pedido 3: Rechazado ---
    pedido_rechazado = Pedido(
        fecha=date.today() - timedelta(days=2),
        sector_id=sector.id,
        estado_pedido_id=estados["Rechazado"].id,
        creado_por_id=usuario.id,
    )
    db.session.add(pedido_rechazado)
    db.session.flush()

    db.session.add(PedidoDetalle(
        pedido_id=pedido_rechazado.id,
        tipo_comida_id=comidas["Cena"].id,
        persona_id=persona3.id,
        tipo_menu_id=menus["Celiaco"].id,
        condicion_id=condiciones["Regular"].id,
    ))

    db.session.add(Autorizacion(
        pedido_id=pedido_rechazado.id,
        usuario_id=usuario.id,
        motivo_rechazo="Sector sin personal habilitado ese día",
    ))
    registrar_operacion(usuario.id, "pedido", pedido_rechazado.id, "rechazar")

    db.session.commit()
    print("Seed OK: pedidos en los 3 estados + auditoría registrada")


if __name__ == "__main__":
    from flask import Flask

    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    db.init_app(app)

    with app.app_context():
        db.create_all()
        seed()
