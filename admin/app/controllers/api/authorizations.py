"""Endpoints de la API para autorizar o rechazar pedidos (Servicio de Alimentación)."""
from flask import g, jsonify, request

from app.controllers.api import api_bp
from app.database.models.configuration import Configuration
from app.services.api import authorizations as servicio
from app.services.api.authorizations import AutorizacionError
from app.utils.api.decorators import api_permission_required, token_required
from app.utils.api.errors import api_error
from app.utils.api.validators.authorization_validators import (
    POR_PAGINA_MAXIMO,
    validar_fecha_modificacion,
    validar_filtros,
    validar_filtros_fechas,
    validar_motivo_obligatorio,
)

# Los cuatro endpoints exigen "pedido_autorizar": es el único permiso de
# pedidos que el Jefe de Servicio no tiene ("pedido_index" y
# "pedido_show" también los tiene el Jefe).
PERMISO_ACCESO = "pedido_autorizar"


def _iso_z(fecha):
    """Formatea un datetime UTC sin zona a ISO 8601 con "Z" (o None)."""
    return None if fecha is None else fecha.isoformat() + "Z"


def _error_regla(error):
    """Traduce una excepción de reglas al formato de error de la API."""
    return api_error(error.codigo_http, error.mensaje, error.detalles)


def _serializar_fecha(fila):
    """Serializa una fecha con pedidos e indica si es de solo lectura.

    ``solo_lectura`` lo calcula el servidor (no el cliente) para que el
    calendario y las reglas de autorización usen el mismo criterio.
    """
    return {
        **fila,
        "fecha": fila["fecha"].isoformat(),
        "solo_lectura": servicio.es_dia_anterior(fila["fecha"]),
    }

def _por_pagina(solicitado):
    """Resuelve el tamaño de página: el pedido, o el ajuste del sistema, con tope de 25."""
    if solicitado:
        return solicitado
    config = Configuration.obtener()
    base = config.items_por_pagina if config is not None else POR_PAGINA_MAXIMO
    return min(base, POR_PAGINA_MAXIMO)


def _serializar_resolucion(pedido):
    """Serializa quién y cuándo resolvió el pedido (None si está pendiente)."""
    autorizacion = pedido.autorizacion
    if autorizacion is None:
        return None
    return {
        "usuario_id": autorizacion.usuario_id,
        "fecha_hora": _iso_z(autorizacion.fecha_hora),
        "motivo_rechazo": autorizacion.motivo_rechazo,
    }


def _serializar_resumen(pedido):
    """Serializa un pedido para el listado, con sus totales."""
    return {
        "id": pedido.id,
        "fecha": pedido.fecha.isoformat(),
        "sector": {"id": pedido.sector.id, "nombre": pedido.sector.nombre},
        "estado": pedido.estado_pedido.nombre,
        # Los días anteriores a hoy no admiten autorizar ni rechazar.
        "solo_lectura": servicio.es_dia_anterior(pedido.fecha),
        "totales": servicio.calcular_totales(pedido),
    }


def _serializar_solicitud(detalle):
    """Serializa una solicitud nominada con su decisión (None si está pendiente)."""
    persona = detalle.persona
    aut = detalle.autorizacion_detalle
    pendiente = detalle.pedido.estado_pedido.nombre == servicio.ESTADO_CONFIRMADO
    return {
        "detalle_id": detalle.id,
        "persona": {
            "id": persona.id,
            "dni": persona.dni,
            "nombre": persona.nombre,
            "apellido": persona.apellido,
        },
        "tipo_comida": detalle.tipo_comida.nombre,
        "tipo_menu": detalle.tipo_menu.nombre,
        "condicion": detalle.condicion.nombre if detalle.condicion else None,
        "autorizada": None if pendiente else bool(aut and aut.autorizada),
    }


def _serializar_detalle(pedido):
    """Serializa un pedido completo para autorizarlo o ver su resolución."""
    datos = _serializar_resumen(pedido)
    datos["creado_por_id"] = pedido.creado_por_id
    datos["resolucion"] = _serializar_resolucion(pedido)
    datos["fecha_modificacion"] = _iso_z(pedido.fecha_modificacion)

    solicitudes = sorted(
        pedido.detalles,
        key=lambda d: (d.tipo_comida_id, d.persona.apellido, d.persona.nombre),
    )
    datos["solicitudes"] = [_serializar_solicitud(d) for d in solicitudes]
    return datos


def _meta(pagina, por_pagina, total):
    """Arma los datos de paginación de una respuesta."""
    paginas = max(1, -(-total // por_pagina))
    return {"pagina": pagina, "por_pagina": por_pagina,
            "total": total, "paginas": paginas}


@api_bp.get("/authorizations")
@token_required
@api_permission_required(PERMISO_ACCESO)
def listar_autorizaciones():
    """Lista pedidos con filtros; con ``agrupar=fecha`` devuelve solo fechas con pedidos."""
    filtros, errores = validar_filtros(request.args)
    if errores:
        return api_error(400, "Solicitud inválida", errores)
    pagina = filtros["pagina"]
    por_pagina = _por_pagina(filtros["por_pagina"])
    if filtros["agrupar"] == "fecha":
        filas, total = servicio.fechas_con_pedidos(filtros, pagina, por_pagina)
        items = [_serializar_fecha(fila) for fila in filas]
    else:
        paginacion = servicio.listar_pedidos(filtros, pagina, por_pagina)
        items = [_serializar_resumen(p) for p in paginacion.items]
        total = paginacion.total
    return jsonify({"items": items, **_meta(pagina, por_pagina, total)}), 200


@api_bp.get("/authorization-dates")
@token_required
@api_permission_required(PERMISO_ACCESO)
def fechas_autorizaciones():
    """Fechas del rango con pedidos, con la cantidad de pendientes, autorizados y rechazados."""
    filtros, errores = validar_filtros_fechas(request.args)
    if errores:
        return api_error(400, "Solicitud inválida", errores)
    # Hay a lo sumo una fila por día: pedir tantas filas como días tiene el
    # rango devuelve todo el calendario en una sola página.
    dias = (filtros["fecha_hasta"] - filtros["fecha_desde"]).days + 1
    filas, total = servicio.fechas_con_pedidos(filtros, 1, dias)
    items = [_serializar_fecha(fila) for fila in filas]
    # "hoy" permite al calendario marcar el día actual y bloquear los
    # anteriores con la fecha del servidor.
    return jsonify({
        "items": items,
        "total": total,
        "hoy": servicio.fecha_actual().isoformat(),
    }), 200

@api_bp.get("/authorizations/<int:request_id>")
@token_required
@api_permission_required(PERMISO_ACCESO)
def detalle_autorizacion(request_id):
    """Devuelve el detalle de un pedido para su autorización."""
    try:
        pedido = servicio.obtener_pedido(request_id)
    except AutorizacionError as error:
        return _error_regla(error)
    return jsonify(_serializar_detalle(pedido)), 200


@api_bp.put("/authorizations/<int:request_id>")
@token_required
@api_permission_required(PERMISO_ACCESO)
def autorizar_pedido(request_id):
    """Autoriza un pedido o corrige su autorización, con control de versión."""
    cuerpo = request.get_json(silent=True)
    if not isinstance(cuerpo, dict):
        return api_error(400, "Solicitud inválida", ["El cuerpo debe ser un objeto JSON."])
    # La clave debe estar, aunque su valor sea null (pedido nunca modificado).
    if "fecha_modificacion" not in cuerpo:
        return api_error(400, "Solicitud inválida",
                         ["'fecha_modificacion' es obligatoria."])
    version, error_version = validar_fecha_modificacion(cuerpo["fecha_modificacion"])
    if error_version:
        return api_error(400, "Solicitud inválida", [error_version])
    try:
        pedido = servicio.resolver_pedido(
            g.current_user, request_id, cuerpo.get("solicitudes"), version
        )
    except AutorizacionError as error:
        return _error_regla(error)
    return jsonify(_serializar_detalle(pedido)), 200


@api_bp.post("/authorizations/<int:request_id>/reject")
@token_required
@api_permission_required("pedido_rechazar")
def rechazar_pedido(request_id):
    """Rechaza un pedido. El motivo es obligatorio."""
    cuerpo = request.get_json(silent=True)
    if not isinstance(cuerpo, dict):
        return api_error(400, "Solicitud inválida", ["El cuerpo debe ser un objeto JSON."])
    try:
        pedido = servicio.rechazar_pedido(
            g.current_user, request_id, cuerpo.get("motivo")
        )
    except AutorizacionError as error:
        return _error_regla(error)
    return jsonify(_serializar_detalle(pedido)), 200
