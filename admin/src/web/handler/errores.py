"""Manejadores globales de errores HTTP para las vistas web y la API."""
from dataclasses import dataclass

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException

from app.utils.api.errors import api_error, es_ruta_api

MENSAJES_API = {
    400: "Solicitud inválida",
    401: "Acceso no autorizado",
    403: "Acceso prohibido",
    404: "El recurso no existe",
    405: "Método no permitido",
    409: "Conflicto",
    415: "Tipo de contenido no soportado",
    500: "Error interno del servidor",
}


@dataclass
class HTTPError:
    """Representa los datos de un error HTTP para mostrar en la plantilla web."""

    code: int
    message: str
    description: str


def bad_request(e):
    """Responde 400 en JSON si es ruta de la API."""
    if es_ruta_api():
        return api_error(400, MENSAJES_API[400])
    return e


def csrf_error(e):
    """Renueva el formulario de login si expiró o se perdió su sesión CSRF."""
    current_app.logger.warning(
        "Solicitud rechazada por token CSRF inválido o vencido (ruta=%s).",
        request.path,
    )
    if request.endpoint == "loginController.login":
        flash(
            "La sesión del formulario expiró. Volvé a ingresar tus credenciales.",
            "warning",
        )
        return redirect(url_for("loginController.login"))
    return e


def not_found(e):
    """Maneja el error 404 devolviendo JSON en la API o la plantilla web."""
    if es_ruta_api():
        return api_error(404, MENSAJES_API[404])
    error = HTTPError(404, "Página no encontrada",
                  "Esa página no existe. Intenta revisar el URL")
    return render_template('error.html', error=error), 404


def not_auth(e):
    """Maneja el error 401 devolviendo JSON en la API o la plantilla web."""
    if es_ruta_api():
        return api_error(401, MENSAJES_API[401])
    error = HTTPError(401, "Acceso no autorizado",
                  "No tienes acceso para entrar a esta página")
    return render_template('error.html', error=error), 401


def forbidden(e):
    """Maneja el error 403 devolviendo JSON en la API o la plantilla web."""
    if es_ruta_api():
        return api_error(403, MENSAJES_API[403])
    error = HTTPError(403, "Acceso prohibido",
                  "No tienes permisos para entrar a esta página")
    return render_template('error.html', error=error), 403


def method_not_allowed(e):
    """Responde 405 en JSON si es ruta de la API."""
    if es_ruta_api():
        return api_error(405, MENSAJES_API[405])
    return e


def conflict(e):
    """Responde 409 en JSON si es ruta de la API."""
    if es_ruta_api():
        return api_error(409, MENSAJES_API[409])
    return e


def unsupported_media_type(e):
    """Responde 415 en JSON si es ruta de la API."""
    if es_ruta_api():
        return api_error(415, MENSAJES_API[415])
    return e


def internal(e):
    """Maneja el error 500 devolviendo JSON en la API o la plantilla web."""
    current_app.logger.error(
        "Error interno 500 en %s %s: %s",
        request.method,
        request.path,
        e,
    )
    if es_ruta_api():
        return api_error(500, MENSAJES_API[500])
    error = HTTPError(500, "Error interno del servidor",
                  "Lo lamentamos. Ocurrió un error en nuestro servidor.")
    return render_template('error.html', error=error), 500


def http_exception(e):
    """Traduce cualquier HTTPException de la API al formato común."""
    if not es_ruta_api():
        return e
    codigo = e.code if isinstance(e.code, int) else 500
    mensaje = MENSAJES_API.get(codigo, "Error en la solicitud")
    return api_error(codigo, mensaje)


def register_error_handlers(app):
    """Registra todos los manejadores de errores HTTP en la aplicación Flask."""
    app.register_error_handler(CSRFError, csrf_error)
    app.register_error_handler(400, bad_request)
    app.register_error_handler(401, not_auth)
    app.register_error_handler(403, forbidden)
    app.register_error_handler(404, not_found)
    app.register_error_handler(405, method_not_allowed)
    app.register_error_handler(409, conflict)
    app.register_error_handler(415, unsupported_media_type)
    app.register_error_handler(500, internal)
    app.register_error_handler(HTTPException, http_exception)