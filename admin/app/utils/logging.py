"""Configuración de logging y sanitización de datos sensibles del backend."""
import logging
import re

from flask import Flask, g, has_request_context, request, session
from flask.logging import default_handler

_PATRONES_SENSIBLES = (
    # Header Authorization: Bearer <token>
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-~+/]+=*", re.IGNORECASE),
    # Hashes de Werkzeug (scrypt / pbkdf2) y bcrypt / argon2
    re.compile(r"\b(?:scrypt|pbkdf2):[^\s'\",}\]]+", re.IGNORECASE),
    re.compile(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}"),
    re.compile(r"\$argon2(?:id|i|d)\$[^\s'\",}\]]+", re.IGNORECASE),
    # Pares clave/valor en JSON, dicts o texto (password, password_hash, token, token_hash, id_token)
    re.compile(
        r"""(["']?(?:password|password_hash|token|token_hash|id_token)["']?\s*[:=]\s*)(?:["'][^"']*["']|[^\s,}\]]+)""",
        re.IGNORECASE,
    ),
)

_CLAVES_SENSIBLES = frozenset({
    "password",
    "password_hash",
    "token",
    "token_hash",
    "id_token",
    "authorization",
})

_METODOS_MUTACION = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def sanitizar_texto(texto: str) -> str:
    """Reemplaza tokens, contraseñas y hashes por ``[REDACTED]`` en un texto.

    Args:
        texto: Cadena a inspeccionar antes de escribirse en el log.

    Returns:
        La cadena con cualquier credencial o hash ocultado.
    """
    resultado = texto
    for patron in _PATRONES_SENSIBLES:
        resultado = (
            patron.sub(r"\1[REDACTED]", resultado)
            if patron.groups
            else patron.sub("[REDACTED]", resultado)
        )
    return resultado


def _sanitizar_valor(valor):
    """Sanitiza recursivamente cadenas, diccionarios y secuencias en argumentos de log."""
    if isinstance(valor, str):
        return sanitizar_texto(valor)
    if isinstance(valor, dict):
        return {
            k: (
                "[REDACTED]"
                if str(k).lower() in _CLAVES_SENSIBLES
                else _sanitizar_valor(v)
            )
            for k, v in valor.items()
        }
    if isinstance(valor, tuple):
        return tuple(_sanitizar_valor(v) for v in valor)
    if isinstance(valor, list):
        return [_sanitizar_valor(v) for v in valor]
    return valor


class FiltroDatosSensibles(logging.Filter):
    """Filtro de logging que impide exponer tokens o hashes de contraseñas."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Sanitiza el mensaje y los argumentos del registro antes de emitirlo.

        Args:
            record: Registro de log interceptado.

        Returns:
            Siempre ``True`` luego de limpiar cualquier dato sensible.
        """
        if isinstance(record.msg, str):
            record.msg = sanitizar_texto(record.msg)
        if record.args:
            record.args = _sanitizar_valor(record.args)
        return True


def _actor_actual_id() -> int | None:
    """Obtiene el ID del usuario autenticado en el request actual, si existe."""
    if not has_request_context():
        return None
    user = g.get("current_user")
    if user is not None and getattr(user, "id", None) is not None:
        return user.id
    return session.get("user_id")


def configure_logging(app: Flask) -> None:
    """Configura el logger de Flask, el filtro seguro y el registro transversal de eventos.

    Args:
        app: Instancia de la aplicación Flask a configurar.
    """
    filtro = FiltroDatosSensibles()
    formato = logging.Formatter(
        "[%(asctime)s] %(levelname)s en %(module)s: %(message)s"
    )

    if not app.logger.handlers:
        app.logger.addHandler(default_handler)

    for handler in app.logger.handlers:
        handler.setFormatter(formato)
        if not any(isinstance(f, FiltroDatosSensibles) for f in handler.filters):
            handler.addFilter(filtro)

    if not any(isinstance(f, FiltroDatosSensibles) for f in app.logger.filters):
        app.logger.addFilter(filtro)

    app.logger.setLevel(logging.INFO)

    app_pkg_logger = logging.getLogger("app")
    app_pkg_logger.setLevel(logging.INFO)
    app_pkg_logger.propagate = False
    for handler in app.logger.handlers:
        if handler not in app_pkg_logger.handlers:
            app_pkg_logger.addHandler(handler)
    if not any(isinstance(f, FiltroDatosSensibles) for f in app_pkg_logger.filters):
        app_pkg_logger.addFilter(filtro)

    @app.after_request
    def _registrar_evento_http(response):
        """Registra de forma centralizada mutaciones y errores HTTP sin exponer secretos."""
        if request.endpoint == "static":
            return response

        status = response.status_code
        actor_id = _actor_actual_id()

        if status >= 500:
            app.logger.error(
                "Error HTTP %s en %s %s (usuario_id=%s).",
                status,
                request.method,
                request.path,
                actor_id,
            )
        elif status >= 400:
            app.logger.warning(
                "Respuesta HTTP %s en %s %s (usuario_id=%s).",
                status,
                request.method,
                request.path,
                actor_id,
            )
        elif request.method in _METODOS_MUTACION:
            app.logger.info(
                "Operación %s %s completada con %s (usuario_id=%s).",
                request.method,
                request.path,
                status,
                actor_id,
            )
        return response