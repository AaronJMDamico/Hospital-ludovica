"""Endpoint para generar los almuerzos de los residentes."""
from flask import current_app, g, jsonify, request

from app.controllers.api import api_bp
from app.services.api import resident_lunches as servicio
from app.services.api.resident_lunches import ErrorAlmuerzo
from app.utils.api.decorators import api_permission_required, token_required
from app.utils.api.errors import api_error
from app.utils.api.validators.resident_lunch_validators import validar_generacion


@api_bp.post("/resident-lunches")
@token_required
@api_permission_required("pedido_autorizar")
def generar_almuerzos_residentes():
    """Genera almuerzos autorizados para los residentes en una fecha o rango."""
    datos, errores = validar_generacion(request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    try:
        resultado = servicio.generar(
            g.current_user,
            datos["fecha_inicio"],
            datos["fecha_fin"],
            datos["excluir"],
        )
    except ErrorAlmuerzo as error:
        return api_error(error.codigo, error.mensaje, error.detalles)
    current_app.logger.info(
        "Almuerzos de residentes generados (usuario_id=%s, cantidad=%s).",
        g.current_user.id,
        resultado["generados"],
    )
    # 201 si se creó algo; 200 si todas las personas fueron omitidas.
    codigo = 201 if resultado["generados"] else 200
    return jsonify(resultado), codigo
