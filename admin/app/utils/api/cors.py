"""Soporte de CORS para las rutas de la API, sin dependencias nuevas."""
import os

from flask import request

from app.utils.api.errors import es_ruta_api

ORIGEN_VITE = "http://localhost:5173"
ORIGEN_PORTAL_PRODUCCION = "https://grupo17.proyecto2026.linti.unlp.edu.ar"
ORIGENES_POR_DEFECTO = (ORIGEN_VITE, ORIGEN_PORTAL_PRODUCCION)
METODOS_PERMITIDOS = "GET, POST, PUT, DELETE, OPTIONS"
HEADERS_PERMITIDOS = "Authorization, Content-Type"
MAX_AGE_PREFLIGHT = "600"


def leer_origenes_permitidos():
    """Lee los orígenes CORS permitidos desde el entorno.

    Variable ausente: el servidor de Vite y el portal de producción.
    Variable vacía o en blanco: lista vacía (CORS deshabilitado). Los
    valores se separan por coma, se recortan, se ignoran los vacíos y se
    les quita una "/" final. Un "*" hace fallar el arranque: no se admite
    el comodín.

    Returns:
        Lista de orígenes permitidos sin barra final.

    Raises:
        ValueError: Si se incluye el comodín ``*``.
    """
    crudo = os.environ.get("API_CORS_ORIGINS")
    if crudo is None:
        return list(ORIGENES_POR_DEFECTO)
    origenes = []
    for valor in crudo.split(","):
        limpio = valor.strip()
        if not limpio:
            continue
        if limpio == "*":
            raise ValueError(
                "API_CORS_ORIGINS no admite el comodín '*': "
                "configurá los orígenes permitidos de forma explícita."
            )
        if limpio.endswith("/"):
            limpio = limpio[:-1]
        origenes.append(limpio)
    return origenes


def init_cors(app):
    """Guarda los orígenes en la config y registra el after_request de CORS."""
    permitidos = leer_origenes_permitidos()
    app.config["API_CORS_ORIGINS"] = permitidos

    @app.after_request
    def aplicar_cors(response):
        """Agrega los encabezados CORS a las respuestas de la API cuando el origen está permitido."""
        if not es_ruta_api():
            return response
        response.vary.add("Origin")
        origen = request.headers.get("Origin")
        if not origen or origen not in permitidos:
            return response
        response.headers["Access-Control-Allow-Origin"] = origen
        if (
            request.method == "OPTIONS"
            and "Access-Control-Request-Method" in request.headers
        ):
            response.headers["Access-Control-Allow-Methods"] = METODOS_PERMITIDOS
            response.headers["Access-Control-Allow-Headers"] = HEADERS_PERMITIDOS
            response.headers["Access-Control-Max-Age"] = MAX_AGE_PREFLIGHT
        return response
