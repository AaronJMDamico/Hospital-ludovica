"""Modelos de autorización de pedidos y su detalle nominado."""
from datetime import datetime

from sqlalchemy.orm import selectinload

from app.extensions import db

ESTADO_AUTORIZADO = "Autorizado"
ESTADO_CONFIRMADO = "Confirmado"


class Authorization(db.Model):
    """Resolución (autorización o rechazo) de un pedido por Alimentación."""

    __tablename__ = "autorizacion"

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(
        db.Integer, db.ForeignKey("pedido.id"), unique=True, nullable=False
    )
    usuario_id = db.Column(db.Integer, db.ForeignKey(
        "usuario.id"), nullable=False)
    fecha_hora = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    motivo_rechazo = db.Column(db.String(255), nullable=True)

    pedido = db.relationship("Request", back_populates="autorizacion")
    usuario = db.relationship("User", back_populates="autorizaciones")

    detalles = db.relationship(
        "AuthorizationDetail",
        back_populates="autorizacion",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Autorizacion pedido_id={self.pedido_id}>"

    @classmethod
    def por_pedido_id(cls, pedido_id: int):
        """Devuelve la autorización asociada al pedido, o None."""
        return db.session.scalar(db.select(cls).where(cls.pedido_id == pedido_id))


class AuthorizationDetail(db.Model):
    """Autorización o no autorización de una solicitud nominada puntual."""

    __tablename__ = "autorizacion_detalle"

    id = db.Column(db.Integer, primary_key=True)
    autorizacion_id = db.Column(
        db.Integer, db.ForeignKey("autorizacion.id"), nullable=False
    )
    pedido_detalle_id = db.Column(
        db.Integer, db.ForeignKey("pedido_detalle.id"), unique=True, nullable=False
    )
    autorizada = db.Column(db.Boolean, nullable=False, default=False)

    autorizacion = db.relationship("Authorization", back_populates="detalles")
    pedido_detalle = db.relationship(
        "RequestDetail", back_populates="autorizacion_detalle"
    )

    entrega_detalle = db.relationship(
        "DeliveryDetail", back_populates="autorizacion_detalle", uselist=False
    )

    @classmethod
    def por_pedido_detalle(cls, detalle_id: int):
        """Devuelve el detalle de autorización por pedido_detalle, o None."""
        return db.session.scalar(
            db.select(cls).where(cls.pedido_detalle_id == detalle_id))

    @classmethod
    def calcular_totales(cls, pedido):
        """Calcula totales pedidos y autorizados a partir de las solicitudes.

        Las autorizadas son None mientras el pedido está pendiente; un
        pedido rechazado tiene 0.
        """
        pendiente = pedido.estado_pedido.nombre == ESTADO_CONFIRMADO
        grupos = {}
        for detalle in pedido.detalles:
            clave = (detalle.tipo_comida.nombre, detalle.tipo_menu.nombre)
            grupo = grupos.setdefault(clave, {"pedidas": 0, "autorizadas": 0})
            grupo["pedidas"] += 1
            aut = detalle.autorizacion_detalle
            if aut is not None and aut.autorizada:
                grupo["autorizadas"] += 1
        por_comida_menu = [
            {
                "tipo_comida": comida,
                "tipo_menu": menu,
                "pedidas": datos["pedidas"],
                "autorizadas": None if pendiente else datos["autorizadas"],
            }
            for (comida, menu), datos in sorted(grupos.items())
        ]
        return {
            "pedidas": sum(g["pedidas"] for g in grupos.values()),
            "autorizadas": None if pendiente else sum(
                g["autorizadas"] for g in grupos.values()
            ),
            "por_comida_menu": por_comida_menu,
        }

    @staticmethod
    def _like(columna, texto):
        """Búsqueda parcial escapando comodines."""
        seguro = texto.replace("\\", "\\\\").replace(
            "%", r"\%").replace("_", r"\_")
        return columna.ilike(f"%{seguro}%", escape="\\")

    @classmethod
    def _comidas_base(cls):
        """Select de solicitudes autorizadas de pedidos en estado Autorizado."""
        from app.database.models.catalogues import RequestState
        from app.database.models.request import Request, RequestDetail
        from app.database.models.staff import Staff

        return (
            db.select(cls)
            .join(RequestDetail, cls.pedido_detalle_id == RequestDetail.id)
            .join(Request, RequestDetail.pedido_id == Request.id)
            .join(RequestState, Request.estado_pedido_id == RequestState.id)
            .join(Staff, RequestDetail.persona_id == Staff.id)
            .where(RequestState.nombre == ESTADO_AUTORIZADO)
            .where(cls.autorizada.is_(True))
            .options(
                selectinload(cls.entrega_detalle),
                selectinload(cls.pedido_detalle).options(
                    selectinload(RequestDetail.persona),
                    selectinload(RequestDetail.tipo_comida),
                    selectinload(RequestDetail.tipo_menu),
                    selectinload(RequestDetail.pedido).selectinload(
                        Request.sector),
                ),
            )
            .order_by(Request.fecha, Staff.apellido, Staff.nombre,
                      RequestDetail.tipo_comida_id, cls.id)
        )

    @classmethod
    def comidas_autorizadas(cls, filtros):
        """Select de comidas autorizadas con filtros opcionales (sin ejecutar)."""
        from app.database.models.request import Request, RequestDetail
        from app.database.models.staff import Staff

        stmt = cls._comidas_base()
        if "fecha" in filtros:
            stmt = stmt.where(Request.fecha == filtros["fecha"])
        if "dni" in filtros:
            stmt = stmt.where(Staff.dni == filtros["dni"])
        if "nombre" in filtros:
            stmt = stmt.where(db.or_(cls._like(Staff.nombre, filtros["nombre"]),
                                     cls._like(Staff.apellido, filtros["nombre"])))
        if "sector_id" in filtros:
            stmt = stmt.where(Request.sector_id == filtros["sector_id"])
        if "tipo_comida_id" in filtros:
            stmt = stmt.where(
                RequestDetail.tipo_comida_id == filtros["tipo_comida_id"])
        return stmt

    @classmethod
    def de_persona(cls, persona_id, fecha):
        """Comidas autorizadas de una persona en una fecha (lista ejecutada)."""
        from app.database.models.request import Request
        from app.database.models.staff import Staff

        stmt = (cls._comidas_base()
                .where(Staff.id == persona_id)
                .where(Request.fecha == fecha))
        return db.session.scalars(stmt).all()
