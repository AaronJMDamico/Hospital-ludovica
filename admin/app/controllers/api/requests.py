"""Consulta y gestión de pedidos nominados por el Jefe de Servicio."""
from flask import g, jsonify, request
from sqlalchemy.orm import selectinload

from app.controllers.api import api_bp
from app.database.models import Staff, StaffType
from app.extensions import db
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
    return None if fecha is None else f"{fecha.isoformat()}Z"


def _resumen_pedido(pedido):
    """Resume cantidades por tipo de comida y estado de autorización."""
    por_comida = {}
    for detalle in pedido.detalles:
        nombre = detalle.tipo_comida.nombre
        fila = por_comida.setdefault(
            nombre,
            {
                "tipo_comida": nombre,
                "solicitadas": 0,
                "regulares": 0,
                "excepciones": 0,
                "autorizadas": 0,
                "no_autorizadas": 0,
            },
        )
        fila["solicitadas"] += 1
        if detalle.condicion.nombre == "Regular":
            fila["regulares"] += 1
        else:
            fila["excepciones"] += 1
        if pedido.estado_pedido.nombre != "Confirmado":
            autorizada = bool(
                detalle.autorizacion_detalle
                and detalle.autorizacion_detalle.autorizada
            )
            fila["autorizadas" if autorizada else "no_autorizadas"] += 1

    return {
        "solicitadas": sum(fila["solicitadas"] for fila in por_comida.values()),
        "autorizadas": (
            None
            if pedido.estado_pedido.nombre == "Confirmado"
            else sum(fila["autorizadas"] for fila in por_comida.values())
        ),
        "por_tipo_comida": sorted(
            por_comida.values(), key=lambda fila: fila["tipo_comida"]
        ),
    }


def _serializar_pedido(pedido, incluir_detalles=False):
    """Serializa datos comunes del pedido y, opcionalmente, sus ítems."""
    datos = {
        "id": pedido.id,
        "sector": {"id": pedido.sector_id, "nombre": pedido.sector.nombre},
        "fecha_pedido": pedido.fecha.isoformat(),
        "estado": pedido.estado_pedido.nombre,
        "fecha_creacion": _fecha_iso(pedido.fecha_creacion),
        "fecha_modificacion": _fecha_iso(pedido.fecha_modificacion),
        "totales": _resumen_pedido(pedido),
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
    return datos


def _traducir_error(error):
    return api_error(error.codigo, error.mensaje, error.detalles)


def _sector_jefe():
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
    """Lista solo los pedidos del sector asociado al Jefe autenticado."""
    sector_id, error = _sector_jefe()
    if error is not None:
        return error
    filtros, errores = validar_filtros_pedidos(request.args)
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)

    paginacion = db.paginate(
        servicio.consulta_pedidos(sector_id, filtros),
        per_page=25,
        error_out=False,
    )
    items = [_serializar_pedido(pedido) for pedido in paginacion.items]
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
        pedido = servicio.obtener_pedido(sector_id, request_id)
    except ErrorPedido as error:
        return _traducir_error(error)
    return jsonify(_serializar_pedido(pedido, incluir_detalles=True)), 200


@api_bp.post("/requests")
@token_required
@api_permission_required("pedido_new")
def crear_pedido():
    """Crea pedidos diarios para cada fecha del rango enviado."""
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
        )
    except ErrorPedido as error:
        return _traducir_error(error)
    respuesta = [
        _serializar_pedido(pedido, incluir_detalles=True)
        for pedido in pedidos
    ]
    return jsonify({"items": respuesta, "total": len(respuesta)}), 201


@api_bp.put("/requests/<int:request_id>")
@token_required
@api_permission_required("pedido_update")
def editar_pedido(request_id):
    """Reemplaza ítems de un pedido solo mientras esté Confirmado."""
    sector_id, error = _sector_jefe()
    if error is not None:
        return error
    datos, errores = validar_actualizacion_pedido(request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    try:
        pedido = servicio.actualizar_pedido(
            g.current_user, sector_id, request_id, datos["items"]
        )
    except ErrorPedido as error:
        return _traducir_error(error)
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
        servicio.eliminar_pedido(g.current_user, sector_id, request_id)
    except ErrorPedido as error:
        return _traducir_error(error)
    return jsonify({"id": request_id, "eliminado": True}), 200


@api_bp.get("/personnel")
@token_required
@api_permission_required("personal_index")
def personal_disponible():
    """Lista personal activo fijo del sector y residentes activos."""
    sector_id, error = _sector_jefe()
    if error is not None:
        return error
    stmt = (
        db.select(Staff)
        .join(StaffType, Staff.tipo_personal_id == StaffType.id)
        .where(
            Staff.activo.is_(True),
            db.or_(
                db.and_(
                    StaffType.requiere_sector.is_(True),
                    Staff.sector_id == sector_id,
                ),
                db.and_(
                    StaffType.nombre == "Residente",
                    Staff.sector_id.is_(None),
                ),
            ),
        )
        .options(
            selectinload(Staff.tipo_personal),
            selectinload(Staff.tipo_menu),
        )
        .order_by(Staff.apellido, Staff.nombre, Staff.id)
    )
    personas = db.session.scalars(stmt).all()
    items = [
        {
            "id": persona.id,
            "dni": persona.dni,
            "nombre": persona.nombre,
            "apellido": persona.apellido,
            "tipo_personal": persona.tipo_personal.nombre,
            "tipo_menu": {
                "id": persona.tipo_menu_id,
                "nombre": persona.tipo_menu.nombre,
            },
            "sector_id": persona.sector_id,
        }
        for persona in personas
    ]
    return jsonify({"items": items, "total": len(items)}), 200
