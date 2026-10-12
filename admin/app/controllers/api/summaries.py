"""API de resúmenes: /api/summaries/{requests,authorizations,deliveries}.

El controlador es deliberadamente fino (MVC): solo traduce HTTP <-> servicio.
Autenticación, permisos, validación y consultas viven en
``app.services.summaries``.
"""
from flask import Blueprint, g, jsonify, request

from app.services.summaries import (
    PERMISO_RESUMEN,
    ResumenError,
    ResumenPermisoError,
    obtener_resumen,
)
from app.utils.decorators import permission_required

# El nombre del blueprint lleva el prefijo ``api_`` para no chocar con el
# blueprint ``summaries`` de la vista web (los nombres deben ser únicos).
bp = Blueprint("api_summaries", __name__, url_prefix="/api/summaries")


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


@bp.get("/requests")
@permission_required(PERMISO_RESUMEN)
def requests_summary():
    """Resumen de pedidos: comidas pedidas según el agrupamiento.

    Roles: Servicio de Alimentación; Jefe de Servicio (solo su sector).
    """
    return _responder("pedidos")


@bp.get("/authorizations")
@permission_required(PERMISO_RESUMEN)
def authorizations_summary():
    """Resumen de autorizaciones: pedidas vs. autorizadas y su diferencia.

    Rol: Servicio de Alimentación.
    """
    return _responder("autorizaciones")


@bp.get("/deliveries")
@permission_required(PERMISO_RESUMEN)
def deliveries_summary():
    """Resumen de entregas: autorizadas vs. entregadas y su diferencia.

    Rol: Servicio de Alimentación.
    """
    return _responder("entregas")
