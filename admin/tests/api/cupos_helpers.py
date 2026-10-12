"""Funciones auxiliares compartidas por los tests de cupos."""
from app.database.models import (
    Authorization,
    AuthorizationDetail,
    Delivery,
    DeliveryDetail,
    FoodType,
    MenuType,
    Quota,
    Request,
    RequestCondition,
    RequestDetail,
    RequestState,
    Staff,
    StaffType,
    User,
)
from app.extensions import db
from app.services.api.quotas import fecha_actual
from tests.constantes import ADMIN_EMAIL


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


def _id_por_nombre(modelo, nombre):
    """Devuelve el id de la fila de catálogo con ese nombre."""
    return db.session.scalar(db.select(modelo.id).where(modelo.nombre == nombre))


def registrar_entregas(app, sector_id, comida, regulares=0, excepciones=0, fecha=None):
    """Registra comidas ya entregadas para un sector, comida y fecha (por defecto hoy).

    Arma lo necesario en la base: personas, pedido autorizado, solicitudes
    nominadas, autorización y entrega. Reutiliza el pedido y la autorización
    si ya existen para ese sector y fecha.
    """
    if regulares + excepciones == 0:
        return
    fecha = fecha or fecha_actual()
    with app.app_context():
        actor = db.session.scalar(db.select(User).where(User.email == ADMIN_EMAIL))
        comida_pk = _id_por_nombre(FoodType, comida)
        menu_id = _id_por_nombre(MenuType, "General")
        tipo_personal_id = _id_por_nombre(StaffType, "Personal Fijo")
        pedido = db.session.scalar(
            db.select(Request).where(
                Request.sector_id == sector_id, Request.fecha == fecha
            )
        )
        if pedido is None:
            pedido = Request(
                fecha=fecha,
                sector_id=sector_id,
                estado_pedido_id=_id_por_nombre(RequestState, "Autorizado"),
                creado_por_id=actor.id,
            )
            db.session.add(pedido)
            db.session.flush()
        autorizacion = pedido.autorizacion
        if autorizacion is None:
            autorizacion = Authorization(pedido_id=pedido.id, usuario_id=actor.id)
            db.session.add(autorizacion)
            db.session.flush()

        condiciones = ["Regular"] * regulares + ["Excepcion"] * excepciones
        inicio = db.session.scalar(db.select(db.func.count(Staff.id)))
        personas = []
        for posicion in range(len(condiciones)):
            persona = Staff(
                dni=f"3{inicio + posicion:07d}",
                nombre="Persona",
                apellido=f"Entrega{inicio + posicion}",
                tipo_personal_id=tipo_personal_id,
                tipo_menu_id=menu_id,
                sector_id=sector_id,
            )
            db.session.add(persona)
            personas.append(persona)
        db.session.flush()

        entrega = Delivery(usuario_id=actor.id, responsable_id=personas[0].id)
        db.session.add(entrega)
        db.session.flush()
        for persona, condicion in zip(personas, condiciones):
            detalle = RequestDetail(
                pedido_id=pedido.id,
                tipo_comida_id=comida_pk,
                persona_id=persona.id,
                tipo_menu_id=menu_id,
                condicion_id=_id_por_nombre(RequestCondition, condicion),
            )
            db.session.add(detalle)
            db.session.flush()
            autorizado = AuthorizationDetail(
                autorizacion_id=autorizacion.id,
                pedido_detalle_id=detalle.id,
                autorizada=True,
            )
            db.session.add(autorizado)
            db.session.flush()
            db.session.add(
                DeliveryDetail(
                    entrega_id=entrega.id,
                    autorizacion_detalle_id=autorizado.id,
                    tipo_menu_id=menu_id,
                )
            )
        db.session.commit()