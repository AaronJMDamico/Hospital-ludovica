# app/services/auditoria.py
"""Funciones de servicio para registrar auditoría de operaciones."""

from app.database.extensions import db
from app.database.models import HistorialOperacion


def registrar_operacion(usuario_id, entidad, entidad_id, accion, detalle=None):
    """Crea un registro de auditoría para una operación relevante del sistema.

    No hace commit por sí sola: se espera que quien la llame haga el
    commit junto con la operación principal, para que ambas queden
    en la misma transacción.
    """
    registro = HistorialOperacion(
        usuario_id=usuario_id,
        entidad=entidad,
        entidad_id=entidad_id,
        accion=accion,
        detalle=detalle,
    )
    db.session.add(registro)
    return registro
