"""Modelo de sectores/servicios del hospital."""
from datetime import datetime

from app.extensions import db
from sqlalchemy import or_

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
    def create(cls, nombre, descripcion, activo, jefes=()) -> "Sector":
        """Crea un sector, le asocia los jefes indicados y lo guarda."""
        sector = cls(nombre=nombre, descripcion=descripcion, activo=activo)
        for jefe in jefes:
            jefe.sector = sector
        db.session.add(sector)
        sector.save()
        return sector

    def save(self) -> None:
        """Confirma la transacción y hace rollback si falla."""
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    def delete(self) -> None:
        """Elimina el sector y confirma la transacción."""
        db.session.delete(self)
        self.save()

    @classmethod
    def search(cls, filters: dict, sort: str = "nombre", direction: str = "asc",
               page: int = 1, per_page: int = 10):
        """Lista sectores con filtros combinables, orden y paginación."""
        stmt = db.select(cls)
        if filters.get("nombre"):
            stmt = stmt.where(cls.nombre.ilike(f"%{filters['nombre']}%"))
        if filters.get("estado"):
            stmt = stmt.where(cls.activo.is_(filters["estado"] == "activo"))
        if filters.get("jefe_id"):
            stmt = stmt.where(
                cls.usuarios.any(db.and_(
                    cls.usuarios.property.mapper.class_.id == filters["jefe_id"],
                    cls.usuarios.property.mapper.class_.rol.has(nombre=filters["jefe_rol"]),
                ))
            )

        columnas = {"nombre": cls.nombre, "fecha_creacion": cls.fecha_creacion}  # lista blanca
        columna = columnas.get(sort, cls.nombre)
        desc = direction == "desc"
        stmt = stmt.order_by(
            columna.desc() if desc else columna.asc(),
            cls.id.desc() if desc else cls.id.asc(),
        )
        return db.paginate(stmt, page=max(page, 1), per_page=per_page, error_out=False)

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

    @classmethod
    def find_by_name(cls, nombre: str, excluir_id: int | None = None) -> "Sector | None":
        """Busca un sector por nombre, ignorando mayúsculas y espacios."""
        normalizado = nombre.strip().casefold()
        return next(
            (s for s in cls.all()
             if s.id != excluir_id and s.nombre.strip().casefold() == normalizado),
            None,
        )

    def tiene_usuarios_activos(self) -> bool:
        """Indica si el sector tiene usuarios activos asignados."""
        cls = type(self)
        return db.session.scalar(
            db.select(cls.id).where(cls.id == self.id, cls.usuarios.any(activo=True))
        ) is not None

    def tiene_asociados(self) -> bool:
        """Indica si el sector tiene usuarios, personal, pedidos o cupos."""
        return bool(self.usuarios or self.personal or self.pedidos or self.cupos)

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
