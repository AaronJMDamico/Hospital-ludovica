"""Modelo de cupos de comensales por sector y tipo de comida."""
from datetime import datetime

from app.extensions import db


class Quota(db.Model):
    """Cantidad máxima de solicitudes regulares para un sector y comida."""

    __tablename__ = "cupo"
    __table_args__ = (
        db.UniqueConstraint(
            "sector_id", "tipo_comida_id", name="uq_cupo_sector_comida"
        ),
        db.CheckConstraint("cantidad > 0", name="ck_cupo_cantidad_positiva"),
    )

    id = db.Column(db.Integer, primary_key=True)
    cantidad = db.Column(db.Integer, nullable=False)
    fecha_creacion = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=datetime.utcnow)

    sector_id = db.Column(db.Integer, db.ForeignKey(
        "sector.id"), nullable=False)
    tipo_comida_id = db.Column(
        db.Integer, db.ForeignKey("tipo_comida.id"), nullable=False
    )

    sector = db.relationship("Sector", back_populates="cupos")
    tipo_comida = db.relationship("FoodType", back_populates="cupos")

    def __repr__(self):
        return f"<Cupo sector_id={self.sector_id} tipo_comida_id={self.tipo_comida_id}>"
