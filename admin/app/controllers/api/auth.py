"""Endpoints de autenticación de la API (login, logout y perfil)."""
import secrets

from flask import current_app, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from app.controllers.api import api_bp
from app.database.models.user import User
from app.services.api.api_token import emitir_token, revocar_token
from app.utils.api.decorators import ROLES_API, token_required
from app.utils.api.errors import api_error
from app.services.api.google_auth import (
    GoogleNoDisponible,
    GoogleTokenInvalido,
    UsuarioGoogleRechazado,
    obtener_usuario_operativo,
    verificar_id_token,
)
from app.utils.api.validators.auth import validar_login, validar_login_google


_MENSAJE_CREDENCIALES = "Correo electrónico o contraseña incorrectos"
_MENSAJE_BLOQUEADO = "Tu cuenta está desactivada. Contactá al administrador."
_MENSAJE_GOOGLE_INVALIDO = "El token de Google es inválido o está vencido."
_MENSAJE_GOOGLE_NO_DISPONIBLE = "El inicio de sesión con Google no está disponible en este momento."

# Hash ficticio para verificar la contraseña cuando el email no existe:
# así el tiempo de respuesta no revela si el usuario existe o no.
_HASH_FICTICIO = generate_password_hash(secrets.token_urlsafe(16))


def _serializar_usuario(usuario):
    """Serializa un usuario para las respuestas de la API.

    Función única compartida por el login y /me: ambos devuelven
    exactamente lo mismo y nunca incluyen datos sensibles.
    """
    sector = usuario.sector
    return {
        "id": usuario.id,
        "nombre": usuario.nombre,
        "apellido": usuario.apellido,
        "email": usuario.email,
        "rol": {"id": usuario.rol.id, "nombre": usuario.rol.nombre},
        "sector": (
            {"id": sector.id, "nombre": sector.nombre}
            if sector is not None
            else None
        ),
    }


def _respuesta_token(usuario):
    """Emite un token Bearer y arma la respuesta de login de la API.

    Compartida por el login con contraseña y el login con Google para
    que ambos devuelvan exactamente el mismo cuerpo.

    Args:
        usuario: Usuario ya autenticado y habilitado para usar la API.

    Returns:
        Tupla ``(respuesta JSON, 200)`` con el token, su tipo, su
        vencimiento en UTC y el usuario serializado.
    """
    token, registro = emitir_token(usuario)
    return jsonify({
        "token": token,
        "tipo": "Bearer",
        "expira": registro.fecha_expiracion.isoformat() + "Z",
        "usuario": _serializar_usuario(usuario),
    }), 200


@api_bp.post("/auth/login")
def login():
    """Autentica con email y contraseña y emite un token Bearer.

    Es un endpoint público: ignora cualquier header Authorization y no
    usa la sesión web (la API solo usa tokens, sin cookies). Si la cuenta
    pertenece a un rol sin acceso al portal (por ejemplo, Administrador),
    responde 401 con el mismo mensaje que ante credenciales inválidas para
    no revelar la validez de la cuenta ni su rol.

    Returns:
        Respuesta JSON: 200 con el token Bearer y el usuario; 400 si el
        cuerpo es inválido; 401 si las credenciales son incorrectas o el
        rol no tiene acceso al portal; 403 si la cuenta operativa está
        desactivada.
    """
    cuerpo = request.get_json(silent=True)
    datos, errores = validar_login(cuerpo)
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    usuario = User.find_by_email(datos["email"])
    candidato = usuario.password_hash if usuario is not None else _HASH_FICTICIO
    if usuario is None or not check_password_hash(candidato, datos["password"]):
        current_app.logger.warning("Login de API rechazado: credenciales inválidas.")
        return api_error(401, _MENSAJE_CREDENCIALES)
    if usuario.rol is None or usuario.rol.nombre not in ROLES_API:
        current_app.logger.warning("Login de API rechazado: rol sin acceso.")
        return api_error(401, _MENSAJE_CREDENCIALES)
    if not usuario.activo:
        current_app.logger.warning("Login de API rechazado: usuario bloqueado.")
        return api_error(403, _MENSAJE_BLOQUEADO)
    current_app.logger.info("Login de API exitoso (usuario_id=%s).", usuario.id)
    return _respuesta_token(usuario)


@api_bp.post("/auth/google")
def login_google():
    """Autentica con un ID token de Google Identity Services.

    Es un endpoint público: no requiere token Bearer ni sesión web.
    Verifica en el servidor la firma, el emisor, el vencimiento y la
    audiencia del ID token antes de evaluar al usuario.

    Returns:
        Respuesta JSON: 200 con el token Bearer y el usuario; 400 si falta
        el ID token; 401 si es inválido o está vencido; 403 si el email no
        está verificado, la cuenta operativa está bloqueada o la cuenta no
        está habilitada para operar en el portal; 503 si la verificación no
        está disponible.
    """
    cuerpo = request.get_json(silent=True)
    datos, errores = validar_login_google(cuerpo)
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    try:
        claims = verificar_id_token(
            datos["id_token"],
            client_id=current_app.config.get("GOOGLE_CLIENT_ID"),
        )
    except GoogleNoDisponible as error:
        current_app.logger.error("Login con Google no disponible: %s", error)
        return api_error(503, _MENSAJE_GOOGLE_NO_DISPONIBLE)
    except GoogleTokenInvalido as error:
        current_app.logger.warning("Login con Google rechazado: %s", error)
        return api_error(401, _MENSAJE_GOOGLE_INVALIDO)

    try:
        usuario = obtener_usuario_operativo(claims)
    except UsuarioGoogleRechazado as error:
        current_app.logger.warning("Login con Google rechazado: %s", error)
        return api_error(403, str(error))
    current_app.logger.info("Login con Google exitoso (usuario_id=%s).", usuario.id)
    return _respuesta_token(usuario)


@api_bp.post("/auth/logout")
@token_required
def logout():
    """Revoca el token usado para cerrar esa sesión (las otras siguen activas)."""
    revocar_token(g.api_token)
    current_app.logger.info("Logout de API (usuario_id=%s).", g.current_user.id)
    return jsonify({"mensaje": "Sesión cerrada correctamente."}), 200


@api_bp.get("/auth/me")
@token_required
def me():
    """Devuelve el usuario del token Bearer, con la misma forma que el login."""
    return jsonify(_serializar_usuario(g.current_user)), 200
