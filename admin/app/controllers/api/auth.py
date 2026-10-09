"""Endpoints de autenticación de la API (login, logout y perfil)."""
import secrets

from flask import current_app, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from app.controllers.api import api_bp
from app.database.models.user import User
from app.services.api_token import (
    emitir_token,
    extraer_token_bearer,
    obtener_token_valido,
    revocar_token,
)
from app.utils.api_errors import api_error
from app.utils.api_validators import validar_login

ROLES_API = ("Jefe de Servicio", "Servicio de Alimentacion", "Sector Comedor")

_MENSAJE_CREDENCIALES = "Correo electrónico o contraseña incorrectos"
_MENSAJE_SIN_AUTORIZACION = "Token de acceso inválido o ausente."
_MENSAJE_BLOQUEADO = "Tu cuenta está desactivada. Contactá al administrador."
_MENSAJE_ROL = "Tu rol no tiene acceso a la API."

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


def _autenticar():
    """Valida el Bearer del request y devuelve ``(registro, error)``.

    Si el token es válido, ``error`` es None; si no, ``registro`` es None
    y ``error`` es la respuesta 401 con un mensaje único que no revela
    el motivo. El punto 11.4 reemplaza este helper por un decorador.
    """
    token = extraer_token_bearer(request.headers.get("Authorization"))
    registro = obtener_token_valido(token)
    if registro is None:
        return None, api_error(401, _MENSAJE_SIN_AUTORIZACION)
    return registro, None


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
        return api_error(403, _MENSAJE_ROL)
    token, registro = emitir_token(usuario)
    current_app.logger.info("Login de API exitoso (usuario_id=%s).", usuario.id)
    return jsonify({
        "token": token,
        "tipo": "Bearer",
        "expira": registro.fecha_expiracion.isoformat() + "Z",
        "usuario": _serializar_usuario(usuario),
    }), 200


@api_bp.post("/auth/logout")
def logout():
    """Revoca el token usado para cerrar esa sesión (las otras siguen activas)."""
    registro, error = _autenticar()
    if error is not None:
        return error
    revocar_token(registro)
    current_app.logger.info("Logout de API (usuario_id=%s).", registro.usuario_id)
    return jsonify({"mensaje": "Sesión cerrada correctamente."}), 200


@api_bp.get("/auth/me")
def me():
    """Devuelve el usuario del token Bearer, con la misma forma que el login."""
    registro, error = _autenticar()
    if error is not None:
        return error
    return jsonify(_serializar_usuario(registro.usuario)), 200
