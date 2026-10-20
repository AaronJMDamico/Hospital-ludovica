"""Modelo de historial de operaciones para trazabilidad y auditoría."""
from datetime import datetime, timezone

from app.extensions import db


class OperationHistory(db.Model):
    """Registro de auditoría de una operación relevante del sistema."""

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "historial_operacion"

    id = db.Column(db.Integer, primary_key=True)
    fecha_hora = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    entidad = db.Column(db.String(80), nullable=False)
    entidad_id = db.Column(db.Integer, nullable=False)
    accion = db.Column(db.String(50), nullable=False)
    detalle = db.Column(db.JSON, nullable=True)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    usuario = db.relationship("User", back_populates="historial")

    # ------------------------------------------------------------------
    # Índices
    # ------------------------------------------------------------------

    __table_args__ = (
        db.Index("ix_historial_entidad", "entidad", "entidad_id"),
    )

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del registro para depuración."""
        return f"<HistorialOperacion {self.entidad}#{self.entidad_id} {self.accion}>"

    # ------------------------------------------------------------------
    # Persistencia (alta)
    # ------------------------------------------------------------------

    @classmethod
    def registrar(cls, *, usuario_id, entidad, entidad_id, accion, detalle=None):
        """Agrega un registro de historial a la sesión (no confirma)."""
        registro = cls(
            usuario_id=usuario_id, entidad=entidad,
            entidad_id=entidad_id, accion=accion, detalle=detalle,
        )
        db.session.add(registro)
        return registro