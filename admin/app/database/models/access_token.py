"""Modelo de tokens de acceso emitidos para autenticar contra la API."""
from datetime import datetime

from app.extensions import db


class AccessToken(db.Model):
    """Token de acceso emitido para un usuario autenticado.

    Nota: se agrega ``token_hash``, que no figura en el diseño original,
    porque el token no debe almacenarse en texto plano en la base de
    datos (mismo criterio que la contraseña); es necesario para poder
    validar y revocar el token sin exponerlo.
    """

    __tablename__ = "token_acceso"

    id = db.Column(db.Integer, primary_key=True)
    token_hash = db.Column(db.String(255), unique=True, nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey(
        "usuario.id"), nullable=False)
    fecha_creacion = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    fecha_expiracion = db.Column(db.DateTime, nullable=False)
    revocado = db.Column(db.Boolean, default=False, nullable=False)

    usuario = db.relationship("User", back_populates="tokens")

    def __repr__(self):
        return f"<TokenAcceso usuario_id={self.usuario_id}>"
