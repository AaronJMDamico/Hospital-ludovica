"""API de resúmenes: /api/summaries/{requests,authorizations,deliveries}.

El controlador es deliberadamente fino (MVC): solo traduce HTTP <-> servicio.
Autenticación, permisos, validación y consultas viven en
``app.services.summaries``.
"""

from flask import Response, g, jsonify, request
from app.controllers.api import api_bp
from app.services.api.summaries import (
    PERMISO_RESUMEN,
    ResumenError,
    ResumenPermisoError,
    exportar_resumen_csv,
    obtener_resumen,
)
from app.utils.api.decorators import api_permission_required, token_required
from app.utils.api.errors import api_error
from app.utils.api.validators.exports import validar_exportacion_csv


def _responder(tipo):
    """Resuelve un resumen y mapea los errores del servicio a códigos HTTP."""
    try:
        es_csv, codigo, mensaje = validar_exportacion_csv(
            request.args, g.current_user
        )
        if codigo:
            return api_error(codigo, mensaje)
        datos = obtener_resumen(g.current_user, tipo, request.args)
        if not es_csv:
            return jsonify(datos), 200
        return Response(
            exportar_resumen_csv(datos),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename=resumen_{tipo}.csv"},
        )
    except ResumenPermisoError as exc:
        return api_error(403, str(exc))
    except ResumenError as exc:
        return api_error(400, str(exc))


@api_bp.get("/summaries/requests")
@token_required
@api_permission_required(PERMISO_RESUMEN)
def requests_summary():
    """Resumen de pedidos: comidas pedidas según el agrupamiento.

    Rol: Servicio de Alimentación y Jefe de Servicio (limitado a su sector).
    """
    return _responder("pedidos")


@api_bp.get("/summaries/authorizations")
@token_required
@api_permission_required(PERMISO_RESUMEN)
def authorizations_summary():
    """Resumen de autorizaciones: pedidas vs. autorizadas y su diferencia.

    Rol: Servicio de Alimentación.
    """
    return _responder("autorizaciones")


@api_bp.get("/summaries/deliveries")
@token_required
@api_permission_required(PERMISO_RESUMEN)
def deliveries_summary():
    """Resumen de entregas: autorizadas vs. entregadas y su diferencia.

    Rol: Servicio de Alimentación.
    """
    return _responder("entregas")
