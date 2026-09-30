"""Modelos de autorización de pedidos y su detalle nominado."""
from datetime import datetime

from app.extensions import db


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

    def __repr__(self):
        return (
            f"<AutorizacionDetalle pedido_detalle_id={self.pedido_detalle_id} "
            f"autorizada={self.autorizada}>"
        )
