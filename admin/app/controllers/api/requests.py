"""Consulta y gestión de pedidos nominados por el Jefe de Servicio."""
from flask import current_app, g, jsonify, request

from app.controllers.api import api_bp
from app.utils.paginations import paginate
from app.services.api import requests as servicio
from app.services.api.requests import ErrorPedido
from app.utils.api.decorators import (
    api_permission_required,
    sector_del_jefe,
    token_required,
)
from app.utils.api.errors import api_error
from app.utils.api.validators.requests import (
    validar_actualizacion_pedido,
    validar_creacion_pedidos,
    validar_filtros_pedidos,
)


def _fecha_iso(fecha):
    """Formatea un datetime UTC sin zona a ISO 8601 con 'Z' (o None si no hay fecha)."""
    return None if fecha is None else f"{fecha.isoformat()}Z"


def _resumen_pedido(pedido, filtros=None):
    """Resume cantidades por tipo de comida y de menú, con condición y autorización.

    Si hay filtros de comida o menú, solo cuentan las solicitudes que
    los cumplen; sin filtros cuenta todas las nominadas.
    """
    filtros = filtros or {}
    por_comida = {}
    por_menu = {}
    for detalle in pedido.detalles:
        nombre_comida = detalle.tipo_comida.nombre
        nombre_menu = detalle.tipo_menu.nombre
        if (
            filtros.get("tipo_comida") is not None
            and nombre_comida != filtros["tipo_comida"]
        ):
            continue
        if (
            filtros.get("tipo_menu") is not None
            and nombre_menu != filtros["tipo_menu"]
        ):
            continue
        fila = por_comida.setdefault(
            nombre_comida,
            {
                "tipo_comida": nombre_comida,
                "solicitadas": 0,
                "regulares": 0,
                "excepciones": 0,
                "autorizadas": 0,
                "no_autorizadas": 0,
            },
        )
        fila_menu = por_menu.setdefault(
            nombre_menu,
            {
                "tipo_menu": nombre_menu,
                "solicitadas": 0,
                "regulares": 0,
                "excepciones": 0,
                "autorizadas": 0,
                "no_autorizadas": 0,
            },
        )
        for actual in (fila, fila_menu):
            actual["solicitadas"] += 1
            if detalle.condicion.nombre == "Regular":
                actual["regulares"] += 1
            else:
                actual["excepciones"] += 1
            if pedido.estado_pedido.nombre != "Confirmado":
                autorizada = bool(
                    detalle.autorizacion_detalle
                    and detalle.autorizacion_detalle.autorizada
                )
                actual["autorizadas" if autorizada else "no_autorizadas"] += 1
            else:
                actual["no_autorizadas"] += 1

    return {
        "solicitadas": sum(fila["solicitadas"] for fila in por_comida.values()),
        "regulares": sum(fila["regulares"] for fila in por_comida.values()),
        "excepciones": sum(fila["excepciones"] for fila in por_comida.values()),
        "autorizadas": (
            None
            if pedido.estado_pedido.nombre == "Confirmado"
            else sum(fila["autorizadas"] for fila in por_comida.values())
        ),
        "por_tipo_comida": list(por_comida.values()),
        "por_tipo_menu": sorted(
            por_menu.values(), key=lambda fila: fila["tipo_menu"]
        ),
    }


def _serializar_pedido(pedido, incluir_detalles=False, filtros=None):
    """Serializa datos comunes del pedido y, opcionalmente, sus ítems."""
    datos = {
        "id": pedido.id,
        "sector": {"id": pedido.sector_id, "nombre": pedido.sector.nombre},
        "fecha_pedido": pedido.fecha.isoformat(),
        "estado": pedido.estado_pedido.nombre,
        "fecha_creacion": _fecha_iso(pedido.fecha_creacion),
        "fecha_modificacion": _fecha_iso(pedido.fecha_modificacion),
        "totales": _resumen_pedido(pedido, filtros),
    }
    if incluir_detalles:
        datos["items"] = [
            {
                "id": detalle.id,
                "persona": {
                    "id": detalle.persona.id,
                    "dni": detalle.persona.dni,
                    "nombre": detalle.persona.nombre,
                    "apellido": detalle.persona.apellido,
                    "activo": detalle.persona.activo,
                },
                "tipo_comida": {
                    "id": detalle.tipo_comida.id,
                    "nombre": detalle.tipo_comida.nombre,
                },
                "tipo_menu": {
                    "id": detalle.tipo_menu.id,
                    "nombre": detalle.tipo_menu.nombre,
                },
                "condicion": detalle.condicion.nombre,
                "autorizada": (
                    None
                    if pedido.estado_pedido.nombre == "Confirmado"
                    else bool(
                        detalle.autorizacion_detalle
                        and detalle.autorizacion_detalle.autorizada
                    )
                ),
                "cantidad_autorizada": (
                    None
                    if pedido.estado_pedido.nombre == "Confirmado"
                    else int(
                        bool(
                            detalle.autorizacion_detalle
                            and detalle.autorizacion_detalle.autorizada
                        )
                    )
                ),
            }
            for detalle in pedido.detalles
        ]
        datos["motivo_rechazo"] = (
            pedido.autorizacion.motivo_rechazo
            if pedido.estado_pedido.nombre == "Rechazado"
            and pedido.autorizacion is not None
            else None
        )
    return datos


def _traducir_error(error):
    """Convierte un ErrorPedido en una respuesta HTTP de error de la API."""
    return api_error(error.codigo, error.mensaje, error.detalles)


def _sector_jefe():
    """Obtiene el sector del Jefe de Servicio autenticado o una respuesta 403."""
    sector_id = sector_del_jefe()
    if sector_id is None:
        return None, api_error(
            403,
            "Esta operación solo está disponible para Jefes de Servicio.",
        )
    return sector_id, None


@api_bp.get("/requests")
@token_required
@api_permission_required("pedido_index")
def listar_pedidos():
    """Lista los pedidos filtrados del sector del Jefe autenticado.

    Args:
        No recibe argumentos; obtiene los filtros del request actual.

    Returns:
        Respuesta JSON paginada con su resumen, o un error de API.

    Raises:
        No propaga errores de dominio.
    """
    sector_id, error = _sector_jefe()
    if error is not None:
        return error
    filtros, errores = validar_filtros_pedidos(request.args)
    if not errores and filtros["tipo_menu"] is not None:
        nombre_menu = servicio.resolver_tipo_menu_filtro(filtros["tipo_menu"])
        if nombre_menu is None:
            errores["tipo_menu"] = "El tipo de menú indicado no existe."
        else:
            filtros["tipo_menu"] = nombre_menu
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)

    paginacion = paginate(servicio.consulta_pedidos(sector_id, filtros))
    items = [
        _serializar_pedido(pedido, filtros=filtros) for pedido in paginacion.items
    ]
    return jsonify(
        {
            "items": items,
            "total": paginacion.total,
            "resumen": servicio.resumen_pedidos(sector_id, filtros),
            "pagina": paginacion.page,
            "paginas": paginacion.pages,
            "por_pagina": paginacion.per_page,
        }
    ), 200


@api_bp.get("/requests/<int:request_id>")
@token_required
@api_permission_required("pedido_show")
def detalle_pedido(request_id):
    """Devuelve un pedido únicamente si pertenece al sector del Jefe."""
    sector_id, error = _sector_jefe()
    if error is not None:
        return error
    try:
        pedido = servicio.obtener_pedido_detalle(sector_id, request_id)
    except ErrorPedido as error:
        return _traducir_error(error)
    return jsonify(_serializar_pedido(pedido, incluir_detalles=True)), 200


@api_bp.post("/requests")
@token_required
@api_permission_required("pedido_new")
def crear_pedido():
    """Valida y crea un pedido por cada fecha no excluida del rango.

    Args:
        No recibe argumentos; obtiene los datos del request actual.

    Returns:
        Respuesta JSON con los pedidos creados o el error correspondiente.

    Raises:
        No propaga errores de dominio; los traduce al formato estándar de la API.
    """
    sector_id, error = _sector_jefe()
    if error is not None:
        return error
    datos, errores = validar_creacion_pedidos(request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    try:
        pedidos = servicio.crear_pedidos(
            g.current_user,
            sector_id,
            datos["fecha_inicio"],
            datos["fecha_fin"],
            datos["items"],
            periodicidad=datos["periodicidad"],
            fechas_excluidas=datos["fechas_excluidas"],
        )
    except ErrorPedido as error:
        return _traducir_error(error)
    current_app.logger.info(
        "Pedidos creados (usuario_id=%s, pedidos=%s).",
        g.current_user.id,
        [pedido.id for pedido in pedidos],
    )
    respuesta = [
        _serializar_pedido(pedido, incluir_detalles=True)
        for pedido in pedidos
    ]
    return jsonify({"items": respuesta, "total": len(respuesta)}), 201


@api_bp.put("/requests/<int:request_id>")
@token_required
@api_permission_required("pedido_update")
def editar_pedido(request_id):
    """Reemplaza ítems de un pedido solo mientras esté Confirmado.

    Args:
        request_id: Identificador del pedido a modificar.

    Returns:
        Respuesta JSON con el pedido actualizado o el error correspondiente.
    """
    sector_id, error = _sector_jefe()
    if error is not None:
        return error
    datos, errores = validar_actualizacion_pedido(request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    try:
        pedido = servicio.actualizar_pedido(
            g.current_user,
            sector_id,
            request_id,
            datos["items"],
            fecha=datos["fecha"],
        )
    except ErrorPedido as error:
        return _traducir_error(error)
    current_app.logger.info(
        "Pedido modificado (usuario_id=%s, pedido_id=%s).",
        g.current_user.id,
        pedido.id,
    )
    return jsonify(_serializar_pedido(pedido, incluir_detalles=True)), 200


@api_bp.delete("/requests/<int:request_id>")
@token_required
@api_permission_required("pedido_destroy")
def borrar_pedido(request_id):
    """Elimina un pedido únicamente si todavía está Confirmado."""
    sector_id, error = _sector_jefe()
    if error is not None:
        return error
    try:
        servicio.exigir_pedido_modificable(sector_id, request_id)
    except ErrorPedido as error:
        return _traducir_error(error)
    try:
        servicio.eliminar_pedido(g.current_user, sector_id, request_id)
    except ErrorPedido as error:
        return _traducir_error(error)
    current_app.logger.info(
        "Pedido eliminado (usuario_id=%s, pedido_id=%s).",
        g.current_user.id,
        request_id,
    )
    return "", 204
