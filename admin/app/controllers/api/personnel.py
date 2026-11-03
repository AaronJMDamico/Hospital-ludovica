"""Endpoints de consulta del personal operativo."""

from flask import g, jsonify, request

from app.controllers.api import api_bp
from app.database.models import Sector
from app.services.api import personnel as servicio
from app.services.api.personnel import ErrorPersonal
from app.utils.api.decorators import (
    MENSAJE_PERMISO,
    api_permission_required,
    sector_del_jefe,
    token_required,
)
from app.utils.api.errors import api_error
from app.utils.api.validators.personnel import validar_filtros_personal, validar_personal


def _serializar_personal(persona):
    """Serializa un miembro del personal con su tipo, menú y sector."""
    return {
        "id": persona.id,
        "dni": persona.dni,
        "nombre": persona.nombre,
        "apellido": persona.apellido,
        "activo": persona.activo,
        "tipo_personal": {
            "id": persona.tipo_personal.id,
            "nombre": persona.tipo_personal.nombre,
        },
        "tipo_menu": {
            "id": persona.tipo_menu.id,
            "nombre": persona.tipo_menu.nombre,
        },
        "sector": (
            {"id": persona.sector.id, "nombre": persona.sector.nombre}
            if persona.sector is not None
            else None
        ),
    }


def _respuesta_paginada(pagina):
    """Formatea una página de personal como respuesta JSON."""
    return jsonify(
        {
            "items": [_serializar_personal(persona) for persona in pagina.items],
            "total": pagina.total,
            "pagina": pagina.page,
            "paginas": pagina.pages,
            "por_pagina": pagina.per_page,
        }
    ), 200


@api_bp.get("/personnel")
@token_required
@api_permission_required("personal_index")
def listar_personal():
    """Lista el personal operativo con filtros y paginación."""
    filtros, errores = validar_filtros_personal(request.args)
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    pagina = servicio.listar_personal(filtros, sector_jefe=sector_del_jefe())
    return _respuesta_paginada(pagina)


@api_bp.get("/personnel/<int:person_id>")
@token_required
@api_permission_required("personal_show")
def detalle_personal(person_id):
    """Devuelve el detalle de un miembro del personal por ID."""
    try:
        persona = servicio.obtener_personal_con_alcance(
            person_id, sector_jefe=sector_del_jefe()
        )
    except ErrorPersonal as error:
        return api_error(error.codigo, error.mensaje, error.detalles)
    if persona is None:
        return api_error(404, "El recurso no existe")
    return jsonify(_serializar_personal(persona)), 200


@api_bp.get("/sectors/<int:sector_id>/personnel")
@token_required
@api_permission_required("personal_index")
def listar_personal_de_sector(sector_id):
    """Lista el personal asignado a un sector específico."""
    if Sector.find_by_id(sector_id) is None:
        return api_error(404, "El recurso no existe")

    sector_jefe = sector_del_jefe()
    if sector_jefe is not None and sector_jefe != sector_id:
        return api_error(403, MENSAJE_PERMISO)

    filtros, errores = validar_filtros_personal(request.args)
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    pagina = servicio.listar_personal_de_sector(sector_id, filtros)
    return _respuesta_paginada(pagina)


@api_bp.post("/personnel")
@token_required
@api_permission_required("personal_new")
def crear_personal():
    """Da de alta un nuevo miembro del personal."""
    datos, errores = validar_personal(request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    try:
        persona = servicio.crear_personal(
            g.current_user,
            datos,
            sector_jefe=sector_del_jefe(),
        )
    except ErrorPersonal as error:
        return api_error(error.codigo, error.mensaje, error.detalles)
    return jsonify(_serializar_personal(persona)), 201


@api_bp.put("/personnel/<int:person_id>")
@token_required
@api_permission_required("personal_update")
def actualizar_personal(person_id):
    """Actualiza los datos de un miembro del personal."""
    persona = servicio.obtener_personal(person_id)
    if persona is None:
        return api_error(404, "El recurso no existe")

    datos, errores = validar_personal(request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    try:
        persona = servicio.actualizar_personal(
            g.current_user,
            persona,
            datos,
            sector_jefe=sector_del_jefe(),
        )
    except ErrorPersonal as error:
        return api_error(error.codigo, error.mensaje, error.detalles)
    return jsonify(_serializar_personal(persona)), 200


@api_bp.delete("/personnel/<int:person_id>")
@token_required
@api_permission_required("personal_destroy")
def eliminar_personal(person_id):
    """Elimina o desactiva un miembro del personal."""
    persona = servicio.obtener_personal(person_id)
    if persona is None:
        return api_error(404, "El recurso no existe")
    try:
        tenia_historial = servicio.eliminar_personal(
            g.current_user,
            persona,
            sector_jefe=sector_del_jefe(),
        )
    except ErrorPersonal as error:
        return api_error(error.codigo, error.mensaje, error.detalles)
    return jsonify(
        {
            "id": person_id,
            "eliminado": not tenia_historial,
            "activo": False if tenia_historial else None,
        }
    ), 200
