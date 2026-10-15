"""Emisión, validación y revocación de tokens de acceso a la API."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import current_app

from app.database.models import AccessToken
from app.extensions import db

TOKEN_BYTES = 32


def _ahora_utc():
    """Hora actual en UTC, sin zona horaria (como se guarda en la base)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def hash_token(token: str) -> str:
    """Calcula el SHA-256 en hexadecimal del token.

    Es determinístico: el mismo token siempre da el mismo hash.
    Solo el hash se guarda en la base; el texto plano, nunca.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def emitir_token(usuario) -> tuple[str, AccessToken]:
    """Emite un token nuevo para el usuario y lo guarda hasheado.

    Cada llamada genera un token distinto y una fila nueva: un usuario
    puede tener varias sesiones abiertas. El texto plano solo existe
    en el valor de retorno, nunca se guarda ni se loguea.
    """
    token = secrets.token_urlsafe(TOKEN_BYTES)
    ahora = _ahora_utc()
    ttl_horas = current_app.config.get("API_TOKEN_TTL_HOURS", 8)
    registro = AccessToken(
        token_hash=hash_token(token),
        usuario_id=usuario.id,
        fecha_creacion=ahora,
        fecha_expiracion=ahora + timedelta(hours=ttl_horas),
        revocado=False,
    )
    db.session.add(registro)
    db.session.commit()
    return token, registro


def obtener_token_valido(token: str | None) -> AccessToken | None:
    """Devuelve el registro del token si es válido, o None.

    Un token vale si existe (por su hash), no está revocado, no venció
    y su usuario sigue activo. Tolera entradas basura (None, texto
    vacío, cualquier string) devolviendo None sin lanzar excepciones.
    """
    try:
        if not isinstance(token, str) or not token:
            return None
        registro = db.session.scalar(
            db.select(AccessToken).where(
                AccessToken.token_hash == hash_token(token)
            )
        )
        if registro is None:
            return None
        if registro.revocado:
            return None
        if registro.fecha_expiracion <= _ahora_utc():
            return None
        if not registro.usuario.activo:
            return None
        return registro
    except Exception:
        return None


def revocar_token(registro: AccessToken) -> None:
    """Marca el token como revocado. Es idempotente y solo afecta a ese registro."""
    registro.revocado = True
    db.session.commit()


def extraer_token_bearer(encabezado: str | None) -> str | None:
    """Extrae el token del header Authorization, o None si no es Bearer válido.

    El esquema es insensible a mayúsculas y el token se devuelve intacto.
    """
    if not isinstance(encabezado, str) or not encabezado:
        return None
    partes = encabezado.split()
    if len(partes) != 2:
        return None
    esquema, token = partes
    if esquema.lower() != "bearer":
        return None
    return token or None
