"""Blueprint base de la API.
Expone rutas públicas de verificación. La autenticación de la API
(token Bearer)."""


from flask import Blueprint, jsonify

api_bp = Blueprint("api", __name__, url_prefix="/api")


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
from app.controllers.api import requests  # noqa: F401 (registra las rutas de pedidos por sector)
from app.controllers.api import quotas  # noqa: F401 (registra las rutas de cupos)
from app.controllers.api import authorized_meals # noqa: F401 (registra las rutas de comidas autorizadas)
from app.controllers.api import deliveries  # noqa: F401 (registra las rutas de entregas)
from app.controllers.api import summaries   # noqa: F401 (registra las rutas de resumenes)
from app.controllers.api import personnel   # noqa: F401 (registra las rutas de personal)