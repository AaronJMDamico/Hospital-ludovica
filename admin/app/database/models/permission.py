"""Modelo de permisos del sistema, siguiendo el patrón modulo_accion."""
from app.extensions import db


class Permission(db.Model):
    """Permiso puntual que puede asignarse a uno o más roles."""

    __tablename__ = "permiso"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    descripcion = db.Column(db.String(255))

    roles = db.relationship(
        "RolePermission", back_populates="permiso", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Permiso {self.nombre}>"
