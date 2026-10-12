"""Consulta de comidas autorizadas y su estado de entrega."""
from sqlalchemy.orm import selectinload

from app.database.models import (
    AuthorizationDetail,
    Request,
    RequestDetail,
    RequestState,
    Staff,
)
from app.extensions import db
from app.utils.paginations import paginate

ESTADO_AUTORIZADO = "Autorizado"


def _consulta_base():
    """Solicitudes nominadas autorizadas de pedidos en estado Autorizado."""
    return (
        db.select(AuthorizationDetail)
        .join(RequestDetail, AuthorizationDetail.pedido_detalle_id == RequestDetail.id)
        .join(Request, RequestDetail.pedido_id == Request.id)
        .join(RequestState, Request.estado_pedido_id == RequestState.id)
        .join(Staff, RequestDetail.persona_id == Staff.id)
        .where(RequestState.nombre == ESTADO_AUTORIZADO)
        .where(AuthorizationDetail.autorizada.is_(True))
        .options(
            selectinload(AuthorizationDetail.entrega_detalle),
            selectinload(AuthorizationDetail.pedido_detalle).options(
                selectinload(RequestDetail.persona),
                selectinload(RequestDetail.tipo_comida),
                selectinload(RequestDetail.tipo_menu),
                selectinload(RequestDetail.pedido).selectinload(Request.sector),
            ),
        )
        .order_by(Request.fecha, Staff.apellido, Staff.nombre,
                  RequestDetail.tipo_comida_id, AuthorizationDetail.id)
    )


def _like(columna, texto):
    """Búsqueda parcial escapando comodines."""
    seguro = texto.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
    return columna.ilike(f"%{seguro}%", escape="\\")


def buscar_comidas_autorizadas(filtros):
    """Devuelve una página de comidas autorizadas según los filtros."""
    stmt = _consulta_base()
    if "fecha" in filtros:
        stmt = stmt.where(Request.fecha == filtros["fecha"])
    if "dni" in filtros:
        stmt = stmt.where(Staff.dni == filtros["dni"])
    if "nombre" in filtros:
        stmt = stmt.where(db.or_(_like(Staff.nombre, filtros["nombre"]),
                                 _like(Staff.apellido, filtros["nombre"])))
    if "sector_id" in filtros:
        stmt = stmt.where(Request.sector_id == filtros["sector_id"])
    if "tipo_comida_id" in filtros:
        stmt = stmt.where(RequestDetail.tipo_comida_id == filtros["tipo_comida_id"])
    return paginate(stmt)


def comidas_de_persona(persona_id, fecha):
    """Todas las comidas autorizadas de una persona en una fecha."""
    stmt = (_consulta_base()
            .where(Staff.id == persona_id)
            .where(Request.fecha == fecha))
    return db.session.scalars(stmt).all()