"""Modelo de historial de operaciones para trazabilidad y auditoría."""
from datetime import datetime

from app.extensions import db


class OperationHistory(db.Model):
    """Registro de auditoría de una operación relevante del sistema."""

    __tablename__ = "historial_operacion"

    id = db.Column(db.Integer, primary_key=True)
    fecha_hora = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey(
        "usuario.id"), nullable=False)
    entidad = db.Column(db.String(80), nullable=False)
    entidad_id = db.Column(db.Integer, nullable=False)
    accion = db.Column(db.String(50), nullable=False)
    detalle = db.Column(db.JSON, nullable=True)

    usuario = db.relationship("User", back_populates="historial")

    __table_args__ = (
        db.Index("ix_historial_entidad", "entidad", "entidad_id"),
    )

    def __repr__(self):
        return f"<HistorialOperacion {self.entidad}#{self.entidad_id} {self.accion}>"

    @classmethod
    def registrar(cls, *, usuario_id, entidad, entidad_id, accion, detalle=None):
        """Agrega un registro de historial a la sesión (no confirma)."""
        registro = cls(
            usuario_id=usuario_id, entidad=entidad,
            entidad_id=entidad_id, accion=accion, detalle=detalle,
        )
        db.session.add(registro)
        return registro