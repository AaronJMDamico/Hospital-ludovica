"""Modelos relacionados con roles y su asociación con permisos."""
from app.extensions import db


class Role(db.Model):
    """Rol de usuario del sistema (Administrador, Jefe de Servicio, etc.)."""

    __tablename__ = "rol"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)
    descripcion = db.Column(db.String(255))

    usuarios = db.relationship("User", back_populates="rol")
    permisos = db.relationship(
        "RolePermission", back_populates="rol", cascade="all, delete-orphan"
    )

    @classmethod
    def find_by_id(cls, rol_id: int) -> "Role | None":
        """Busca un rol por ID."""
        return db.session.get(cls, rol_id)

    @classmethod
    def all(cls):
        return db.session.scalars(db.select(cls).order_by(cls.nombre)).all()

    def __repr__(self):
        return f"<Rol {self.nombre}>"


class RolePermission(db.Model):
    """Tabla intermedia que asocia roles con permisos (relación N:M)."""

    __tablename__ = "rol_permiso"
    __table_args__ = (
        db.UniqueConstraint("rol_id", "permiso_id", name="uq_rol_permiso"),
    )

    id = db.Column(db.Integer, primary_key=True)
    rol_id = db.Column(
        db.Integer, db.ForeignKey("rol.id", ondelete="CASCADE"), nullable=False
    )
    permiso_id = db.Column(
        db.Integer, db.ForeignKey("permiso.id", ondelete="CASCADE"), nullable=False
    )

    rol = db.relationship("Role", back_populates="permisos")
    permiso = db.relationship("Permission", back_populates="roles")

    def __repr__(self):
        return f"<RolPermiso rol_id={self.rol_id} permiso_id={self.permiso_id}>"
