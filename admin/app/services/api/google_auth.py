"""Verificación de ID tokens emitidos por Google Identity Services."""
from google.auth import exceptions as google_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.database.models.user import User
from app.utils.api.decorators import ROLES_API


# ----------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------

# Tolerancia ante pequeñas diferencias de reloj entre el servidor y Google.
_TOLERANCIA_RELOJ_SEGUNDOS = 10

MENSAJE_EMAIL_NO_VERIFICADO = "El email de la cuenta de Google no está verificado."
MENSAJE_NO_REGISTRADO = (
    "No fue posible iniciar sesión con esta cuenta de Google."
)
MENSAJE_BLOQUEADO = "Tu cuenta está desactivada. Contactá al administrador."

# Transporte HTTP reutilizable para descargar los certificados públicos de Google.
_transporte = google_requests.Request()


# ----------------------------------------------------------------------
# Errores
# ----------------------------------------------------------------------

class GoogleTokenInvalido(Exception):
    """El ID token no superó la verificación (firma, emisor, vencimiento o audiencia)."""


class GoogleNoDisponible(Exception):
    """No se pudo verificar el token por falta de configuración o error de red."""


class UsuarioGoogleRechazado(Exception):
    """La cuenta de Google es válida pero no corresponde a un usuario operativo."""


# ----------------------------------------------------------------------
# Verificación y validación de usuario
# ----------------------------------------------------------------------

def verificar_id_token(token: str, *, client_id: str | None) -> dict:
    """Verifica un ID token de Google y devuelve sus claims.

    Usa ``google-auth`` para comprobar la firma con los certificados
    públicos de Google, el emisor (``accounts.google.com``), el
    vencimiento (``exp``/``iat``) y que la audiencia sea ``client_id``.

    Args:
        token: ID token (JWT) recibido desde Google Identity Services.
        client_id: Client ID de OAuth configurado en ``GOOGLE_CLIENT_ID``.

    Returns:
        Diccionario con los claims del token (``email``, ``email_verified``,
        ``sub``, etc.).

    Raises:
        GoogleNoDisponible: Si ``client_id`` no está configurado o no se
            pudieron descargar los certificados de Google.
        GoogleTokenInvalido: Si la firma, el emisor, el vencimiento o la
            audiencia no son válidos, o el token está mal formado.
    """
    if not client_id:
        # Sin audiencia, google-auth omite el chequeo de 'aud': nunca verificar así.
        raise GoogleNoDisponible("GOOGLE_CLIENT_ID no está configurado.")
    try:
        return google_id_token.verify_oauth2_token(
            token,
            _transporte,
            audience=client_id,
            clock_skew_in_seconds=_TOLERANCIA_RELOJ_SEGUNDOS,
        )
    except google_exceptions.TransportError as error:
        raise GoogleNoDisponible(
            "No se pudieron obtener los certificados de Google."
        ) from error
    except (ValueError, google_exceptions.GoogleAuthError) as error:
        # ValueError: firma, vencimiento, audiencia o formato inválidos.
        # GoogleAuthError: emisor incorrecto.
        raise GoogleTokenInvalido(str(error)) from error


def obtener_usuario_operativo(claims: dict) -> User:
    """Obtiene el usuario operativo asociado a los claims de Google.

    No da de alta usuarios: el email verificado tiene que pertenecer a
    un usuario ya registrado, activo y con un rol operativo habilitado en
    ``ROLES_API``. Para cuentas inexistentes o con rol sin acceso al portal
    (como Administrador) lanza el mismo mensaje genérico sin revelar la
    validez de la cuenta ni su rol.

    Args:
        claims: Claims de un ID token ya verificado con ``verificar_id_token``.

    Returns:
        El ``User`` habilitado para recibir un token Bearer.

    Raises:
        UsuarioGoogleRechazado: Si el email no está verificado, la cuenta no
            está habilitada para operar en el portal (no existe o tiene rol
            sin acceso) o la cuenta operativa está bloqueada.
    """
    email = claims.get("email")
    if claims.get("email_verified") is not True or not isinstance(email, str):
        raise UsuarioGoogleRechazado(MENSAJE_EMAIL_NO_VERIFICADO)
    usuario = User.find_by_email(email.strip().lower())
    if usuario is None or usuario.rol is None or usuario.rol.nombre not in ROLES_API:
        raise UsuarioGoogleRechazado(MENSAJE_NO_REGISTRADO)
    if not usuario.activo:
        raise UsuarioGoogleRechazado(MENSAJE_BLOQUEADO)
    return usuario