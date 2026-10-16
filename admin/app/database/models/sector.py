"""Modelo de sectores/servicios del hospital."""
from datetime import datetime

from sqlalchemy import or_

from app.extensions import db


class Sector(db.Model):
    """Sector o servicio del hospital al que pertenece personal y jefes."""

    __tablename__ = "sector"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), unique=True, nullable=False)
    descripcion = db.Column(db.String(255))
    activo = db.Column(db.Boolean, default=True, nullable=False)
    fecha_creacion = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=datetime.utcnow)

    usuarios = db.relationship("User", back_populates="sector")
    personal = db.relationship("Staff", back_populates="sector")
    cupos = db.relationship("Quota", back_populates="sector")
    pedidos = db.relationship("Request", back_populates="sector")

    @classmethod
    def find_by_id(cls, sector_id: int) -> "Sector | None":
        """Busca un sector por ID."""
        return db.session.get(cls, sector_id)

    @classmethod
    def all(cls) -> list["Sector"]:
        """Devuelve todos los sectores ordenados por nombre."""
        return db.session.scalars(db.select(cls).order_by(cls.nombre)).all()

    @classmethod
    def all_active(cls):
        """Devuelve los sectores activos ordenados por nombre."""
        return db.session.scalars(
            db.select(cls).where(cls.activo.is_(True)).order_by(cls.nombre)
        ).all()

    def __repr__(self):
        return f"<Sector {self.nombre}>"

    @classmethod
    def listar_activos(cls, incluir_id=None):
        """Sectores activos, más opcionalmente uno inactivo (el actual de una persona)."""
        return db.session.scalars(
            db.select(cls)
            .where(or_(cls.activo.is_(True), cls.id == incluir_id))
            .order_by(cls.nombre)
        ).all()
