"""Endpoint para generar en bloque almuerzos autorizados de residentes."""
from flask import g, jsonify, request

from app.controllers.api import api_bp
from app.services.api.resident_lunches import (
    ErrorAlmuerzosResidentes,
    generar_almuerzos,
)
from app.utils.api.decorators import api_permission_required, token_required
from app.utils.api.errors import api_error
from app.utils.api.validators.resident_lunches import validar_generacion_almuerzos


@api_bp.post("/resident-lunches")
@token_required
@api_permission_required("pedido_autorizar")
def generar_almuerzos_residentes():
    """Genera almuerzos autorizados en fechas solicitadas con exclusiones.

    Returns:
        Respuesta JSON con la cantidad generada y omisiones justificadas.
    """
    datos, errores = validar_generacion_almuerzos(
        request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    try:
        resultado = generar_almuerzos(
            g.current_user,
            datos["fecha_inicio"],
            datos["fecha_fin"],
            datos["excluir_persona_ids"],
        )
    except ErrorAlmuerzosResidentes as error:
        return api_error(error.codigo, error.mensaje, error.detalles)
    return jsonify(resultado), 201 if resultado["generados"] else 200
