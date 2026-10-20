"""Modelo de permisos del sistema, siguiendo el patrón modulo_accion."""
from app.extensions import db


class Permission(db.Model):
    """Permiso puntual que puede asignarse a uno o más roles.

    El nombre sigue el patrón ``modulo_accion`` (p. ej. ``pedido_index`` o
    ``usuario_bloquear``). La asignación a roles se hace mediante la tabla
    intermedia ``RolePermission``.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "permiso"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    descripcion = db.Column(db.String(255))

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    roles = db.relationship(
        "RolePermission", back_populates="permiso", cascade="all, delete-orphan"
    )

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del permiso para depuración."""
        return f"<Permiso {self.nombre}>"