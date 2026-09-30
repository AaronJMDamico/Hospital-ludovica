c"""Modelo de usuarios de la aplicación privada y las interfaces operativas."""
from datetime import datetime

from app.extensions import db


class User(db.Model):
    """Usuario que accede al sistema con un rol y permisos determinados.

    Nota: se agrega ``password_hash``, que no figura en el diseño original,
    porque la consigna exige almacenar la contraseña mediante hash seguro
    y nunca en texto plano; sin este campo no es posible implementar login.
    """

    __tablename__ = "usuario"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    nombre = db.Column(db.String(80), nullable=False)
    apellido = db.Column(db.String(80), nullable=False)
    dni = db.Column(db.String(10), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    fecha_creacion = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=datetime.utcnow)

    rol_id = db.Column(db.Integer, db.ForeignKey("rol.id"), nullable=False)
    sector_id = db.Column(
        db.Integer, db.ForeignKey("sector.id"), nullable=True)

    rol = db.relationship("Role", back_populates="usuarios")
    sector = db.relationship("Sector", back_populates="usuarios")
    personal = db.relationship(
        "Staff", back_populates="usuario", uselist=False)
    tokens = db.relationship(
        "AccessToken", back_populates="usuario", cascade="all, delete-orphan"
    )
    pedidos_creados = db.relationship(
        "Request", back_populates="creado_por", foreign_keys="Request.creado_por_id"
    )
    pedidos_modificados = db.relationship(
        "Request",
        back_populates="modificado_por",
        foreign_keys="Request.modificado_por_id",
    )
    autorizaciones = db.relationship("Authorization", back_populates="usuario")
    entregas = db.relationship("Delivery", back_populates="usuario")
    historial = db.relationship("OperationHistory", back_populates="usuario")

    def __repr__(self):
        return f"<Usuario {self.email}>"
