"""Registro de entregas de comidas por el Sector Comedor."""
from datetime import date, datetime, timedelta

from flask import current_app
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.database.models import (
    AuthorizationDetail,
    Delivery,
    DeliveryDetail,
    FoodType,
    MenuType,
    Request,
    RequestDetail,
    RequestState,
    Staff,
)
from app.extensions import db
from app.utils.paginations import paginate

ESTADO_AUTORIZADO = "Autorizado"


class ErrorEntrega(Exception):
    """Error de negocio al registrar una entrega, con su código HTTP."""

    def __init__(self, codigo, mensaje, detalles=None):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def _comidas_autorizadas(persona_ids, tipo_comida_id, fecha):
    """Solicitudes autorizadas de esas personas para esa comida y fecha."""
    stmt = (
        db.select(AuthorizationDetail)
        .join(RequestDetail, AuthorizationDetail.pedido_detalle_id == RequestDetail.id)
        .join(Request, RequestDetail.pedido_id == Request.id)
        .join(RequestState, Request.estado_pedido_id == RequestState.id)
        .where(RequestState.nombre == ESTADO_AUTORIZADO)
        .where(AuthorizationDetail.autorizada.is_(True))
        .where(Request.fecha == fecha)
        .where(RequestDetail.tipo_comida_id == tipo_comida_id)
        .where(RequestDetail.persona_id.in_(persona_ids))
        .options(
            selectinload(AuthorizationDetail.entrega_detalle),
            selectinload(AuthorizationDetail.pedido_detalle),
        )
        .order_by(AuthorizationDetail.id)
    )
    return db.session.scalars(stmt).all()


def registrar_entrega(usuario, persona_ids, tipo_comida_id, tipo_menu_id,
                      responsable_id):
    """Registra en una sola transacción la entrega de una comida a varias personas.

    La fecha de la comida es hoy y la fecha/hora de la entrega, y el usuario,
    se completan en el servidor. Levanta ``ErrorEntrega`` (400 o 409) si alguna
    persona no puede retirar; en ese caso no se registra ninguna.
    """
    errores = {}
    if db.session.get(FoodType, tipo_comida_id) is None:
        errores["tipo_comida_id"] = "El tipo de comida no existe."
    if db.session.get(MenuType, tipo_menu_id) is None:
        errores["tipo_menu_id"] = "El tipo de menú no existe."
    if db.session.get(Staff, responsable_id) is None:
        errores["responsable_id"] = "El responsable del retiro no existe."
    if errores:
        raise ErrorEntrega(400, "Solicitud inválida", errores)

    por_persona = {}
    for detalle in _comidas_autorizadas(persona_ids, tipo_comida_id, date.today()):
        por_persona.setdefault(detalle.pedido_detalle.persona_id, []).append(detalle)

    sin_autorizacion = [p for p in persona_ids if p not in por_persona]
    if sin_autorizacion:
        raise ErrorEntrega(
            400, "Hay personas sin autorización vigente para esa comida y fecha.",
            {"persona_ids": sin_autorizacion})

    elegidos, ya_entregadas = [], []
    for persona_id in persona_ids:
        pendientes = [d for d in por_persona[persona_id] if d.entrega_detalle is None]
        if pendientes:
            elegidos.append(pendientes[0])
        else:
            ya_entregadas.append(persona_id)
    if ya_entregadas:
        current_app.logger.warning(
            "Entrega duplicada rechazada (usuario_id=%s, personas=%s).",
            usuario.id, ya_entregadas)
        raise ErrorEntrega(
            409, "Hay personas con esa comida ya entregada.",
            {"persona_ids": ya_entregadas})

    menu_distinto = [d.pedido_detalle.persona_id for d in elegidos
                     if d.pedido_detalle.tipo_menu_id != tipo_menu_id]
    if menu_distinto:
        raise ErrorEntrega(
            400, "El tipo de menú no coincide con el autorizado.",
            {"persona_ids": menu_distinto})

    try:
        entrega = Delivery(usuario_id=usuario.id, responsable_id=responsable_id)
        db.session.add(entrega)
        db.session.flush()
        for detalle in elegidos:
            db.session.add(DeliveryDetail(
                entrega_id=entrega.id, autorizacion_detalle_id=detalle.id,
                tipo_menu_id=tipo_menu_id))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.warning(
            "Entrega duplicada por concurrencia (usuario_id=%s, personas=%s).",
            usuario.id, persona_ids)
        raise ErrorEntrega(409, "Alguna comida ya fue entregada en otra operación.")

    current_app.logger.info(
        "Entrega registrada (entrega_id=%s, usuario_id=%s, personas=%s, tipo_comida_id=%s).",
        entrega.id, usuario.id, persona_ids, tipo_comida_id)
    return entrega

def buscar_entregas(filtros):
    """Devuelve una página de entregas, las más recientes primero.

    ``sector_id`` y ``tipo_comida_id`` filtran por las comidas que incluye
    cada entrega (una entrega aparece si al menos una de sus comidas cumple).
    """
    stmt = (
        db.select(Delivery)
        .options(
            selectinload(Delivery.usuario),
            selectinload(Delivery.responsable),
            selectinload(Delivery.detalles).options(
                selectinload(DeliveryDetail.tipo_menu),
                selectinload(DeliveryDetail.autorizacion_detalle)
                .selectinload(AuthorizationDetail.pedido_detalle)
                .options(
                    selectinload(RequestDetail.persona),
                    selectinload(RequestDetail.tipo_comida),
                ),
            ),
        )
        .order_by(Delivery.fecha_hora.desc(), Delivery.id.desc())
    )
    if "fecha" in filtros:
        inicio = datetime.combine(filtros["fecha"], datetime.min.time())
        stmt = stmt.where(Delivery.fecha_hora >= inicio,
                          Delivery.fecha_hora < inicio + timedelta(days=1))
    if "sector_id" in filtros or "tipo_comida_id" in filtros:
        comidas = (
            db.select(DeliveryDetail.id)
            .join(AuthorizationDetail,
                  DeliveryDetail.autorizacion_detalle_id == AuthorizationDetail.id)
            .join(RequestDetail,
                  AuthorizationDetail.pedido_detalle_id == RequestDetail.id)
            .join(Request, RequestDetail.pedido_id == Request.id)
            .where(DeliveryDetail.entrega_id == Delivery.id)
        )
        if "sector_id" in filtros:
            comidas = comidas.where(Request.sector_id == filtros["sector_id"])
        if "tipo_comida_id" in filtros:
            comidas = comidas.where(
                RequestDetail.tipo_comida_id == filtros["tipo_comida_id"])
        stmt = stmt.where(comidas.exists())
    return paginate(stmt)