"""Endpoints de resumen de entregas de la API."""
from flask import Blueprint, g, request

from app.services.summaries import (
    ResumenError,
    ResumenPermisoError,
    obtener_resumen_entregas_diarias,
)
from app.utils.api_decorators import (
    MENSAJE_PERMISO,
    api_permission_required,
    token_required,
)
from app.utils.api_errors import api_error

bp = Blueprint(
    "api_deliveries",
    __name__,
    url_prefix="/api/deliveries",
)


@bp.get("/summary")
@token_required
@api_permission_required("resumen_index")
def deliveries_summary():
    """Devuelve autorizaciones y entregas agrupadas por comida y menú."""
    try:
        resumen = obtener_resumen_entregas_diarias(
            g.current_user,
            request.args,
        )
        return resumen, 200
    except ResumenPermisoError as error:
        return api_error(403, str(error))
    except ResumenError as error:
        return api_error(400, str(error))