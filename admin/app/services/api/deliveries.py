"""Registro de entregas de comidas por el Sector Comedor."""
from datetime import date
from flask import current_app
from sqlalchemy.exc import IntegrityError
from app.database.models import (
    AuthorizationDetail,
    Delivery,
    FoodType,
    MenuType,
    Staff,
)
from app.utils.paginations import paginate


class ErrorEntrega(Exception):
    """Error de negocio al registrar una entrega, con su código HTTP."""

    def __init__(self, codigo, mensaje, detalles=None):
        """Inicializa el error de entrega con código HTTP, mensaje y detalles."""
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def registrar_entrega(usuario, persona_ids, tipo_comida_id, tipo_menu_id,
                      responsable_id):
    """Registra en una sola transacción la entrega de una comida a varias personas.

    La fecha de la comida es hoy y la fecha/hora de la entrega, y el usuario,
    se completan en el servidor. Levanta ``ErrorEntrega`` (400 o 409) si alguna
    persona no puede retirar; en ese caso no se registra ninguna.
    """
    errores = {}
    if FoodType.find_by_id(tipo_comida_id) is None:
        errores["tipo_comida_id"] = "El tipo de comida no existe."
    if MenuType.find_by_id(tipo_menu_id) is None:
        errores["tipo_menu_id"] = "El tipo de menú no existe."
    if Staff.obtener(responsable_id) is None:
        errores["responsable_id"] = "El responsable del retiro no existe."
    if errores:
        raise ErrorEntrega(400, "Solicitud inválida", errores)

    por_persona = {}
    for detalle in AuthorizationDetail.de_personas_y_comida(
            persona_ids, tipo_comida_id, date.today()
    ):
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
        entrega = Delivery.crear_con_detalles(
            usuario_id=usuario.id,
            responsable_id=responsable_id,
            autorizacion_detalles=elegidos,
            tipo_menu_id=tipo_menu_id,
        )
    except IntegrityError:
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
    return paginate(Delivery.consulta_filtrada(filtros))
