"""Modelos de entregas de comidas y su detalle nominado."""
from datetime import datetime, timezone

from app.extensions import db


class Delivery(db.Model):
    """Operación de entrega de una o varias comidas por el Sector Comedor.

    Registra quién la realizó (``usuario``), cuándo (``fecha_hora``) y el
    miembro del personal que retiró las comidas (``responsable``). El detalle
    de cada comida entregada se guarda en ``DeliveryDetail``.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "entrega"

    id = db.Column(db.Integer, primary_key=True)
    fecha_hora = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    responsable_id = db.Column(db.Integer, db.ForeignKey("personal.id"), nullable=False)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    usuario = db.relationship("User", back_populates="entregas")
    responsable = db.relationship("Staff", back_populates="entregas_retiradas")

    detalles = db.relationship(
        "DeliveryDetail", back_populates="entrega", cascade="all, delete-orphan"
    )

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible de la entrega para depuración."""
        return f"<Entrega id={self.id} responsable_id={self.responsable_id}>"


class DeliveryDetail(db.Model):
    """Comida puntual entregada dentro de una operación de entrega.

    Cada detalle se vincula con un único ``AuthorizationDetail`` (restricción
    ``unique``), de modo que una comida autorizada no pueda entregarse más de
    una vez.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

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

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    entrega = db.relationship("Delivery", back_populates="detalles")
    autorizacion_detalle = db.relationship(
        "AuthorizationDetail", back_populates="entrega_detalle"
    )
    tipo_menu = db.relationship("MenuType", back_populates="entrega_detalles")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del detalle de entrega para depuración."""
        return f"<EntregaDetalle entrega_id={self.entrega_id}>"