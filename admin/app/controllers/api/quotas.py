"""CRUD básico de cupos de comensales por sector y tipo de comida."""
from flask import g, jsonify, request

from app.controllers.api import api_bp
from app.database.models import Quota
from app.extensions import db
from app.services.api.quotas import (
    CupoDuplicadoError,
    CuposError,
    consulta_cupos,
    crear_cupo,
    modificar_cupo,
    obtener_cupo_por_id,
    resolver_tipo_comida,
)
from app.utils.api.decorators import (
    MENSAJE_PERMISO,
    api_permission_required,
    sector_del_jefe,
    token_required,
)
from app.utils.api.errors import api_error
from app.utils.paginations import paginate
from app.utils.api.validators.quota_validators import validar_cupo, validar_filtros_cupos


def _iso_z(fecha):
    """Formatea un datetime UTC sin zona a ISO 8601 con "Z" (o None si no hay fecha)."""
    if fecha is None:
        return None
    return fecha.isoformat() + "Z"


def _serializar_cupo(cupo):
    """Serializa un cupo con su sector y el nombre del tipo de comida."""
    return {
        "id": cupo.id,
        "sector": {"id": cupo.sector.id, "nombre": cupo.sector.nombre},
        "comida": cupo.tipo_comida.nombre,
        "cantidad": cupo.cantidad,
        "fecha_creacion": _iso_z(cupo.fecha_creacion),
        "fecha_modificacion": _iso_z(cupo.fecha_modificacion),
    }


def _resolver_tipo_comida(datos):
    """Devuelve ``(tipo_comida, error)`` para un body ya validado."""
    tipo_comida = resolver_tipo_comida(datos["comida"])
    if tipo_comida is None:
        return None, api_error(
            400, "Solicitud inválida", detalles={"comida": "El tipo de comida indicado no existe."}
        )
    return tipo_comida, None


def _traducir_error_cupo(error):
    """Traduce las excepciones del servicio a respuestas de la API."""
    if isinstance(error, CupoDuplicadoError):
        return api_error(409, str(error))
    return api_error(400, "Solicitud inválida", detalles=error.detalles)


@api_bp.get("/quotas")
@token_required
@api_permission_required("cupo_index")
def listar_cupos():
    """Lista los cupos paginados, con filtros opcionales por sector y comida."""
    filtros, errores = validar_filtros_cupos(request.args)
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    alcance = sector_del_jefe()
    if alcance is not None:
        if request.args.get("sector") is not None and filtros["sector"] != alcance:
            return api_error(403, MENSAJE_PERMISO)
        sector_id = alcance
    else:
        sector_id = filtros["sector"]
    consulta = consulta_cupos(sector_id=sector_id)
    if filtros["comida"] is not None:
        tipo_comida = resolver_tipo_comida(filtros["comida"])
        if tipo_comida is None:
            consulta = consulta.where(db.false())
        else:
            consulta = consulta.where(Quota.tipo_comida_id == tipo_comida.id)
    paginacion = paginate(consulta)
    items = [_serializar_cupo(cupo) for cupo in paginacion.items]
    return jsonify({
        "items": items,
        "total": paginacion.total,
        "pagina": paginacion.page,
        "paginas": paginacion.pages,
        "por_pagina": paginacion.per_page,
    }), 200


@api_bp.post("/quotas")
@token_required
@api_permission_required("cupo_new")
def nuevo_cupo():
    """Crea un cupo y lo devuelve con 201."""
    datos, errores = validar_cupo(request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    tipo_comida, error = _resolver_tipo_comida(datos)
    if error is not None:
        return error
    try:
        cupo = crear_cupo(g.current_user, datos["sector_id"], tipo_comida.id, datos["cantidad"])
    except (CuposError, CupoDuplicadoError) as error:
        return _traducir_error_cupo(error)
    return jsonify(_serializar_cupo(cupo)), 201


@api_bp.get("/quotas/<int:quota_id>")
@token_required
@api_permission_required("cupo_show")
def detalle_cupo(quota_id):
    """Devuelve un cupo por id."""
    cupo = obtener_cupo_por_id(quota_id)
    if cupo is None:
        return api_error(404, "El recurso no existe")
    alcance = sector_del_jefe()
    if alcance is not None and cupo.sector_id != alcance:
        return api_error(403, MENSAJE_PERMISO)
    return jsonify(_serializar_cupo(cupo)), 200


@api_bp.put("/quotas/<int:quota_id>")
@token_required
@api_permission_required("cupo_update")
def editar_cupo(quota_id):
    """Reemplaza sector, comida y cantidad de un cupo."""
    cupo = obtener_cupo_por_id(quota_id)
    if cupo is None:
        return api_error(404, "El recurso no existe")
    datos, errores = validar_cupo(request.get_json(silent=True))
    if errores:
        return api_error(400, "Solicitud inválida", detalles=errores)
    tipo_comida, error = _resolver_tipo_comida(datos)
    if error is not None:
        return error
    try:
        modificar_cupo(g.current_user, cupo, datos["sector_id"], tipo_comida.id, datos["cantidad"])
    except (CuposError, CupoDuplicadoError) as error:
        return _traducir_error_cupo(error)
    return jsonify(_serializar_cupo(cupo)), 200
