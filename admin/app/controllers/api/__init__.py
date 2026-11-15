"""Blueprint base de la API.
Expone rutas públicas de verificación. La autenticación de la API
(token Bearer)."""


from flask import Blueprint, jsonify, request
from app.services.api.configuration import obtener_configuracion_api
from app.utils.api.errors import api_error


api_bp = Blueprint("api", __name__, url_prefix="/api")


from app.controllers.api import resident_lunches  # noqa: E402,F401


MENSAJE_MANTENIMIENTO_POR_DEFECTO = (
    "El sitio se encuentra en mantenimiento. Intente nuevamente más tarde."
)


@api_bp.before_request
def bloquear_api_durante_mantenimiento():
    """Devuelve 503 antes de autenticar si la API está en mantenimiento.

    GET /api/configuration y las solicitudes OPTIONS siguen disponibles.
    No modifica ``g``; al devolver una respuesta, Flask continúa con los
    manejadores ``after_request`` de la aplicación, incluido CORS.

    Args:
        None.

    Returns:
        ``None`` para permitir la solicitud o una respuesta JSON 503.

    Raises:
        No propaga errores de dominio.
    """
    if request.method == "OPTIONS" or (
        request.method == "GET" and request.endpoint == "api.leer_configuracion"
    ):
        return None

    configuracion = obtener_configuracion_api()
    if configuracion is None or not configuracion["sitio_en_mantenimiento"]:
        return None

    mensaje = configuracion["mensaje_mantenimiento"]
    if not isinstance(mensaje, str) or not mensaje.strip():
        mensaje = MENSAJE_MANTENIMIENTO_POR_DEFECTO
    else:
        mensaje = mensaje.strip()
    return api_error(503, mensaje)


@api_bp.get("/health")
def health():
    """Verifica que el blueprint de la API está montado.

    Ruta pública y temporal: sirve para probar el montaje y el 405.
    El equipo puede borrarla o ajustarla si define otra cosa.
    """
    return jsonify({"estado": "ok"}), 200


from app.controllers.api import auth  # noqa: F401  (registra las rutas de autenticación)
from app.controllers.api import general  # noqa: F401  (registra las rutas de datos generales)
from app.controllers.api import authorizations  # noqa: F401  (registra las rutas de autorización de pedidos)
from app.controllers.api import resident_lunches  # noqa: F401 (registra la generación masiva de almuerzos de residentes)
from app.controllers.api import requests  # noqa: F401 (registra las rutas de pedidos por sector)
from app.controllers.api import quotas  # noqa: F401 (registra las rutas de cupos)
from app.controllers.api import authorized_meals # noqa: F401 (registra las rutas de comidas autorizadas)
from app.controllers.api import deliveries  # noqa: F401 (registra las rutas de entregas)
from app.controllers.api import summaries   # noqa: F401 (registra las rutas de resumenes)
from app.controllers.api import personnel   # noqa: F401 (registra las rutas de personal)
