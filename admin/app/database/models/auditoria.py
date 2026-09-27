from datetime import datetime
from app.database.extensions import db


class HistorialOperacion(db.Model):
    __tablename__ = "historial_operacion"
    id = db.Column(db.Integer, primary_key=True)
    fecha_hora = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    entidad = db.Column(db.String(50), nullable=False)
    entidad_id = db.Column(db.Integer, nullable=False)
    # crear/modificar/eliminar/autorizar/rechazar/entregar
    accion = db.Column(db.String(30), nullable=False)
    detalle = db.Column(db.JSON, nullable=True)

    usuario_id = db.Column(db.Integer, db.ForeignKey(
        "usuario.id"), nullable=False)

    __table_args__ = (
        db.Index("ix_historial_entidad", "entidad", "entidad_id"),
    )
