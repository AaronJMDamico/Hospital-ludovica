"""Endpoints de autenticación de la API (login, logout y perfil)."""
import secrets

from flask import current_app, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from app.controllers.api import api_bp
from app.database.models.user import User
from app.services.api.api_token import emitir_token, revocar_token
from app.utils.api.decorators import MENSAJE_ROL, ROLES_API, token_required
from app.utils.api.errors import api_error
from app.utils.api.validators.auth import validar_login

_MENSAJE_CREDENCIALES = "Correo electrónico o contraseña incorrectos"
_MENSAJE_BLOQUEADO = "Tu cuenta está desactivada. Contactá al administrador."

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


@api_bp.post("/auth/login")
def login():
    """Autentica con email y contraseña y emite un token Bearer.

    Es un endpoint público: ignora cualquier header Authorization y no
    usa la sesión web (la API solo usa tokens, sin cookies).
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
    if not usuario.activo:
        current_app.logger.warning("Login de API rechazado: usuario bloqueado.")
        return api_error(403, _MENSAJE_BLOQUEADO)
    if usuario.rol.nombre not in ROLES_API:
        current_app.logger.warning("Login de API rechazado: rol sin acceso.")
        return api_error(403, MENSAJE_ROL)
    token, registro = emitir_token(usuario)
    current_app.logger.info("Login de API exitoso (usuario_id=%s).", usuario.id)
    return jsonify({
        "token": token,
        "tipo": "Bearer",
        "expira": registro.fecha_expiracion.isoformat() + "Z",
        "usuario": _serializar_usuario(usuario),
    }), 200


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
