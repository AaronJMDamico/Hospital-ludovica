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

    # ------------------------------------------------------------------
    # Persistencia y búsquedas
    # ------------------------------------------------------------------

    @classmethod
    def crear(cls, *, token_hash: str, usuario_id: int,
              fecha_creacion, fecha_expiracion) -> "AccessToken":
        """Crea y guarda un nuevo token de acceso en la base de datos."""
        try:
            registro = cls(
                token_hash=token_hash,
                usuario_id=usuario_id,
                fecha_creacion=fecha_creacion,
                fecha_expiracion=fecha_expiracion,
                revocado=False,
            )
            db.session.add(registro)
            db.session.commit()
            return registro
        except Exception:
            db.session.rollback()
            raise

    @classmethod
    def por_hash(cls, token_hash: str) -> "AccessToken | None":
        """Busca un token por su hash SHA-256."""
        return db.session.scalar(
            db.select(cls).where(cls.token_hash == token_hash)
        )

    def revocar(self) -> None:
        """Marca el token como revocado y confirma la transacción."""
        try:
            self.revocado = True
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
