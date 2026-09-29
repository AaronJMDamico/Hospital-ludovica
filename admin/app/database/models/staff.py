"""Modelo del personal del hospital que puede incluirse en pedidos de comida."""
from datetime import datetime

from app.extensions import db


class Staff(db.Model):
    """Persona del hospital que puede ser incorporada a pedidos de comida.

    No necesariamente tiene una cuenta de usuario asociada: representa a
    quien recibe la comida, no a quien opera el sistema.
    """

    __tablename__ = "personal"

    id = db.Column(db.Integer, primary_key=True)
    dni = db.Column(db.String(10), unique=True, nullable=False)
    nombre = db.Column(db.String(80), nullable=False)
    apellido = db.Column(db.String(80), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    fecha_creacion = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=datetime.utcnow)

    tipo_personal_id = db.Column(
        db.Integer, db.ForeignKey("tipo_personal.id"), nullable=False
    )
    tipo_menu_id = db.Column(db.Integer, db.ForeignKey(
        "tipo_menu.id"), nullable=False)
    sector_id = db.Column(
        db.Integer, db.ForeignKey("sector.id"), nullable=True)
    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), unique=True, nullable=True
    )

    tipo_personal = db.relationship("StaffType", back_populates="personal")
    tipo_menu = db.relationship("MenuType", back_populates="personal")
    sector = db.relationship("Sector", back_populates="personal")
    usuario = db.relationship("User", back_populates="personal")

    pedido_detalles = db.relationship(
        "RequestDetail", back_populates="persona")
    entregas_retiradas = db.relationship(
        "Delivery", back_populates="responsable")

    def __repr__(self):
        return f"<Personal {self.apellido}, {self.nombre} ({self.dni})>"
