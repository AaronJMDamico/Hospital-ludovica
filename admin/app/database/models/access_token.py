"""Modelo de tokens de acceso emitidos para autenticar contra la API."""
from datetime import datetime, timezone

from app.extensions import db


class AccessToken(db.Model):
    """Token de acceso emitido para un usuario autenticado.

    Cada token tiene una fecha de expiración (``fecha_expiracion``) y puede
    revocarse antes de tiempo mediante el flag ``revocado``. Solo se guarda
    su hash, nunca el valor en texto plano.

    Nota: se agrega ``token_hash``, que no figura en el diseño original,
    porque el token no debe almacenarse en texto plano en la base de
    datos (mismo criterio que la contraseña); es necesario para poder
    validar y revocar el token sin exponerlo.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "token_acceso"

    id = db.Column(db.Integer, primary_key=True)
    token_hash = db.Column(db.String(255), unique=True, nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)
    fecha_expiracion = db.Column(db.DateTime, nullable=False)
    revocado = db.Column(db.Boolean, default=False, nullable=False)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    usuario = db.relationship("User", back_populates="tokens")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del token para depuración (sin exponer el hash)."""
        return f"<TokenAcceso usuario_id={self.usuario_id}>"