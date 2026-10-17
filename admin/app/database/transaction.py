"""Transacción atómica reutilizable por los services."""
from contextlib import contextmanager

from app.extensions import db


@contextmanager
def transaccion():
    """Confirma al salir del bloque y hace rollback si algo falla."""
    try:
        yield
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise