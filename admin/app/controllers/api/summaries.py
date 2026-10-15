"""API de resúmenes: /api/summaries/{requests,authorizations,deliveries}.

El controlador es deliberadamente fino (MVC): solo traduce HTTP <-> servicio.
Autenticación, permisos, validación y consultas viven en
``app.services.summaries``.
"""
from flask import g, jsonify, request

from app.services.summaries import (
    PERMISO_RESUMEN,
    ResumenError,
    ResumenPermisoError,
    obtener_resumen,
)
from app.utils.decorators import permission_required
from app.controllers.api import api_bp



def _responder(tipo):
    """Resuelve un resumen y mapea los errores del servicio a códigos HTTP.

    * Sin sesión -> 401 (lo resuelve ``login_required_api`` antes de llegar).
    * Sin permiso o rol, o jefe sin sector -> 403.
    * Filtros/agrupamientos inválidos -> 400.
    """
    try:
        return jsonify(obtener_resumen(g.current_user, tipo, request.args))
    except ResumenPermisoError as exc:
        return jsonify(error=str(exc)), 403
    except ResumenError as exc:
        return jsonify(error=str(exc)), 400


@api_bp.get("/summaries/requests")
@permission_required(PERMISO_RESUMEN)
def requests_summary():
    """Resumen de pedidos: comidas pedidas según el agrupamiento.

    Roles: Servicio de Alimentación; Jefe de Servicio (solo su sector).
    """
    return _responder("pedidos")


@api_bp.get("/summaries/authorizations")
@permission_required(PERMISO_RESUMEN)
def authorizations_summary():
    """Resumen de autorizaciones: pedidas vs. autorizadas y su diferencia.

    Rol: Servicio de Alimentación.
    """
    return _responder("autorizaciones")


@api_bp.get("/summaries/deliveries")
@permission_required(PERMISO_RESUMEN)
def deliveries_summary():
    """Resumen de entregas: autorizadas vs. entregadas y su diferencia.

    Rol: Servicio de Alimentación.
    """
    return _responder("entregas")
