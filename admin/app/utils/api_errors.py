"""Utilidades para las respuestas de error de la API."""

from flask import jsonify, request


def es_ruta_api():
    """Indica si el request actual pertenece a la API.

    Devuelve ``True`` para ``/api`` exacto y para cualquier ruta
    que empiece con ``/api/``.
    """
    path = request.path or ""
    return path == "/api" or path.startswith("/api/")


def api_error(codigo, mensaje, detalles=None):
    """Arma una respuesta de error JSON con el formato común.

    El cuerpo siempre tiene la forma
    ``{"error": {"codigo": ..., "mensaje": ...}}`` y solo incluye
    ``detalles`` cuando se pasa un valor distinto de ``None``.
    """
    error = {"codigo": codigo, "mensaje": mensaje}
    if detalles is not None:
        error["detalles"] = detalles
    return jsonify({"error": error}), codigo
