"""Endpoints de entregas de comidas del Sector Comedor."""
from flask import g, jsonify, request
from app.controllers.api import api_bp
from app.database.models import Delivery
from app.services.api.deliveries import (
    ErrorEntrega,
    buscar_entregas,
    registrar_entrega,
)
from app.services.api.summaries import (
    ResumenError,
    ResumenPermisoError,
    obtener_resumen_entregas_diarias,
)
from app.utils.api.decorators import api_permission_required, token_required
from app.utils.api.errors import api_error
from app.utils.api.validators.deliveries import validar_entrega, validar_filtros_entregas


def _serializar_persona(persona):
    """Serializa a una persona (personal)."""
    return {"id": persona.id, "dni": persona.dni,
            "nombre": persona.nombre, "apellido": persona.apellido}


def _serializar_entrega(entrega):
    """Serializa una entrega con sus personas y el responsable del retiro."""
    items = []
    for detalle in entrega.detalles:
        pedido_detalle = detalle.autorizacion_detalle.pedido_detalle
        items.append({
            "autorizacion_detalle_id": detalle.autorizacion_detalle_id,
            "persona": _serializar_persona(pedido_detalle.persona),
            "tipo_comida": {"id": pedido_detalle.tipo_comida.id,
                            "nombre": pedido_detalle.tipo_comida.nombre},
            "tipo_menu": {"id": detalle.tipo_menu.id,
                          "nombre": detalle.tipo_menu.nombre},
        })
    usuario = entrega.usuario
    responsable = (
        _serializar_persona(entrega.responsable)
        if entrega.responsable is not None
        else {
            "dni": entrega.responsable_dni,
            "nombre": entrega.responsable_nombre,
            "apellido": entrega.responsable_apellido,
        }
    )
    return {
        "id": entrega.id,
        "fecha_hora": entrega.fecha_hora.isoformat() + "Z",
        "usuario": {"id": usuario.id, "nombre": usuario.nombre,
                    "apellido": usuario.apellido},
        "responsable": responsable,
        "items": items,
        "total": len(items),
    }


@api_bp.post("/deliveries")
@token_required
@api_permission_required("entrega_new")
def crear_entrega():
    """Registra la entrega de una comida a una o varias personas."""
    datos, errores = validar_entrega(request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    try:
        entrega = registrar_entrega(
            g.current_user,
            datos["person_ids"],
            datos["tipo_comida"],
            datos.get("responsable_id"),
            datos.get("responsable_tercero"),
        )
    except ErrorEntrega as error:
        return api_error(error.codigo, error.mensaje, detalles=error.detalles)
    return jsonify(_serializar_entrega(entrega)), 201


@api_bp.get("/deliveries")
@token_required
@api_permission_required("entrega_index")
def listar_entregas():
    """Lista las entregas registradas, con filtros opcionales y paginación."""
    filtros, errores = validar_filtros_entregas(request.args)
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    pagina = buscar_entregas(filtros)
    return jsonify({
        "items": [_serializar_entrega(e) for e in pagina.items],
        "total": pagina.total,
        "pagina": pagina.page,
        "paginas": pagina.pages,
    }), 200


@api_bp.get("/deliveries/<int:delivery_id>")
@token_required
@api_permission_required("entrega_show")
def detalle_entrega(delivery_id):
    """Devuelve el detalle completo de una entrega."""
    entrega = Delivery.find_by_id(delivery_id)
    if entrega is None:
        return api_error(404, "El recurso no existe")
    return jsonify(_serializar_entrega(entrega)), 200


@api_bp.get("/deliveries/summary")
@token_required
@api_permission_required("resumen_index")
def daily_deliveries_summary():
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
