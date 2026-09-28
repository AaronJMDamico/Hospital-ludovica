"""Modelos de pedidos de comida y su detalle nominado."""
from datetime import datetime

from app.extensions import db


class Request(db.Model):
    """Pedido de comidas de un sector para una fecha determinada."""

    __tablename__ = "pedido"
    __table_args__ = (
        db.UniqueConstraint("sector_id", "fecha", name="uq_pedido_sector_fecha"),
    )

    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=datetime.utcnow)

    sector_id = db.Column(db.Integer, db.ForeignKey("sector.id"), nullable=False)
    estado_pedido_id = db.Column(
        db.Integer, db.ForeignKey("estado_pedido.id"), nullable=False
    )
    creado_por_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    modificado_por_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), nullable=True
    )

    sector = db.relationship("Sector", back_populates="pedidos")
    estado_pedido = db.relationship("EstadoPedido", back_populates="pedidos")
    creado_por = db.relationship(
        "Usuario", foreign_keys=[creado_por_id], back_populates="pedidos_creados"
    )
    modificado_por = db.relationship(
        "Usuario",
        foreign_keys=[modificado_por_id],
        back_populates="pedidos_modificados",
    )

    detalles = db.relationship(
        "PedidoDetalle", back_populates="pedido", cascade="all, delete-orphan"
    )
    autorizacion = db.relationship(
        "Autorizacion", back_populates="pedido", uselist=False
    )

    def __repr__(self):
        return f"<Pedido sector_id={self.sector_id} fecha={self.fecha}>"


class RequestDetail(db.Model):
    """Solicitud nominada de una comida para una persona dentro de un pedido."""

    __tablename__ = "pedido_detalle"
    __table_args__ = (
        db.UniqueConstraint(
            "pedido_id",
            "tipo_comida_id",
            "persona_id",
            name="uq_pedido_detalle_persona_comida",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    pedido_id = db.Column(
        db.Integer, db.ForeignKey("pedido.id", ondelete="CASCADE"), nullable=False
    )
    tipo_comida_id = db.Column(
        db.Integer, db.ForeignKey("tipo_comida.id"), nullable=False
    )
    persona_id = db.Column(db.Integer, db.ForeignKey("personal.id"), nullable=False)
    tipo_menu_id = db.Column(db.Integer, db.ForeignKey("tipo_menu.id"), nullable=False)
    condicion_id = db.Column(
        db.Integer, db.ForeignKey("condicion_solicitud.id"), nullable=False
    )

    pedido = db.relationship("Pedido", back_populates="detalles")
    tipo_comida = db.relationship("TipoComida", back_populates="pedido_detalles")
    persona = db.relationship("Personal", back_populates="pedido_detalles")
    tipo_menu = db.relationship("TipoMenu", back_populates="pedido_detalles")
    condicion = db.relationship("CondicionSolicitud", back_populates="pedido_detalles")

    autorizacion_detalle = db.relationship(
        "AutorizacionDetalle", back_populates="pedido_detalle", uselist=False
    )

    def __repr__(self):
        return (
            f"<PedidoDetalle pedido_id={self.pedido_id} "
            f"persona_id={self.persona_id}>"
        )
