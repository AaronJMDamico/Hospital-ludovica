"""Consulta de comidas autorizadas para el Sector Comedor."""

from flask import Response, g, jsonify, request

from app.controllers.api import api_bp
from app.services.api.authorized_meals import (
    buscar_comidas_autorizadas,
    comidas_de_persona,
    exportar_comidas_autorizadas_csv,
    obtener_persona,
)
from app.utils.api.decorators import api_permission_required, token_required
from app.utils.api.errors import api_error
from app.utils.api.validators.authorized_meals import validar_filtros_comidas_autorizadas, validar_fecha_opcional


def _serializar_comida(detalle_aut):
    """Serializa una comida autorizada indicando si ya fue entregada."""
    pedido_detalle = detalle_aut.pedido_detalle
    persona = pedido_detalle.persona
    entrega = detalle_aut.entrega_detalle
    return {
        "autorizacion_detalle_id": detalle_aut.id,
        "fecha": pedido_detalle.pedido.fecha.isoformat(),
        "sector": {"id": pedido_detalle.pedido.sector_id,
                   "nombre": pedido_detalle.pedido.sector.nombre},
        "persona": {"id": persona.id, "dni": persona.dni,
                    "nombre": persona.nombre, "apellido": persona.apellido},
        "tipo_comida": {"id": pedido_detalle.tipo_comida.id,
                        "nombre": pedido_detalle.tipo_comida.nombre},
        "tipo_menu": {"id": pedido_detalle.tipo_menu.id,
                      "nombre": pedido_detalle.tipo_menu.nombre},
        "entregada": entrega is not None,
        "entrega_id": entrega.entrega_id if entrega else None,
    }


@api_bp.get("/authorized-meals")
@token_required
@api_permission_required("comida_autorizada_index")
def listar_comidas_autorizadas():
    """Lista comidas autorizadas filtrando por fecha, DNI, nombre, sector o comida."""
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
    filtros, errores = validar_filtros_comidas_autorizadas(
        request.args, exigir_filtro=not es_csv
    )
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    if es_csv:
        return Response(
            exportar_comidas_autorizadas_csv(filtros),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=comidas_autorizadas.csv"},
        )
    pagina = buscar_comidas_autorizadas(filtros)
    items = [_serializar_comida(d) for d in pagina.items]
    return jsonify({
        "items": items,
        "total": pagina.total,
        "pagina": pagina.page,
        "paginas": pagina.pages,
        "entregadas": sum(1 for i in items if i["entregada"]),
    }), 200


@api_bp.get("/authorized-meals/<int:person_id>")
@token_required
@api_permission_required("comida_autorizada_show")
def comidas_autorizadas_de_persona(person_id):
    """Comidas autorizadas de una persona en una fecha (por defecto hoy)."""
    persona = obtener_persona(person_id)
    if persona is None:
        return api_error(404, "El recurso no existe")
    fecha, errores = validar_fecha_opcional(request.args)
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    items = [_serializar_comida(d)
             for d in comidas_de_persona(person_id, fecha)]
    return jsonify({
        "persona": {"id": persona.id, "dni": persona.dni,
                    "nombre": persona.nombre, "apellido": persona.apellido},
        "fecha": fecha.isoformat(),
        "items": items,
        "total": len(items),
    }), 200
