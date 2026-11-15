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


def _responder(tipo):
    """Resuelve un resumen y mapea los errores del servicio a códigos HTTP."""
    try:
        formato = request.args.get("formato", "").lower()
        if formato not in {"", "csv"}:
            return api_error(400, "El formato debe ser csv.")
        es_csv = formato == "csv"
        if es_csv and g.current_user.rol.nombre != "Servicio de Alimentacion":
            return api_error(403, "La exportación CSV está reservada a Servicio de Alimentacion.")
        if es_csv and (
            not request.args.get("fecha_inicio") or not request.args.get("fecha_fin")
        ):
            return api_error(400, "fecha_inicio y fecha_fin son obligatorias para CSV.")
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

    Roles: Servicio de Alimentación; Jefe de Servicio (solo su sector).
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
