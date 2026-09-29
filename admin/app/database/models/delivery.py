"""Modelos de entregas de comidas y su detalle nominado."""
from datetime import datetime

from app.extensions import db


class Delivery(db.Model):
    """Operación de entrega de una o varias comidas por el Sector Comedor."""

    __tablename__ = "entrega"

    id = db.Column(db.Integer, primary_key=True)
    fecha_hora = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey(
        "usuario.id"), nullable=False)
    responsable_id = db.Column(
        db.Integer, db.ForeignKey("personal.id"), nullable=False)

    usuario = db.relationship("User", back_populates="entregas")
    responsable = db.relationship("Staff", back_populates="entregas_retiradas")

    detalles = db.relationship(
        "DeliveryDetail", back_populates="entrega", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Entrega id={self.id} responsable_id={self.responsable_id}>"


class DeliveryDetail(db.Model):
    """Comida puntual entregada dentro de una operación de entrega."""

    __tablename__ = "entrega_detalle"

    id = db.Column(db.Integer, primary_key=True)
    entrega_id = db.Column(db.Integer, db.ForeignKey(
        "entrega.id"), nullable=False)
    autorizacion_detalle_id = db.Column(
        db.Integer,
        db.ForeignKey("autorizacion_detalle.id"),
        unique=True,
        nullable=False,
    )
    tipo_menu_id = db.Column(db.Integer, db.ForeignKey(
        "tipo_menu.id"), nullable=False)

    entrega = db.relationship("Delivery", back_populates="detalles")
    autorizacion_detalle = db.relationship(
        "AuthorizationDetail", back_populates="entrega_detalle"
    )
    tipo_menu = db.relationship("MenuType", back_populates="entrega_detalles")

    def __repr__(self):
        return f"<EntregaDetalle entrega_id={self.entrega_id}>"
