"""Datos generales de solo lectura de la API (sectores, catálogos y ajustes)."""
from flask import current_app, jsonify, request

from app.controllers.api import api_bp
from app.database.models import Sector
from app.database.models.catalogues import MenuType, StaffType
from app.extensions import db
from app.services.api.configuration import obtener_configuracion_api
from app.utils.api.decorators import api_permission_required, token_required
from app.utils.api.errors import api_error

ESTADOS_SECTORES = ("activo", "todos")


def _iso_z(fecha):
    """Formatea un datetime UTC sin zona a ISO 8601 con "Z" (o None si no hay fecha)."""
    if fecha is None:
        return None
    return fecha.isoformat() + "Z"


def _serializar_sector(sector):
    """Serializa un sector para el listado."""
    return {
        "id": sector.id,
        "nombre": sector.nombre,
        "descripcion": sector.descripcion,
        "estado": "activo" if sector.activo else "inactivo",
    }


def _serializar_sector_detalle(sector):
    """Serializa un sector con sus fechas de trazabilidad."""
    datos = _serializar_sector(sector)
    datos["fecha_creacion"] = _iso_z(sector.fecha_creacion)
    datos["fecha_modificacion"] = _iso_z(sector.fecha_modificacion)
    return datos


def _serializar_tipo_menu(tipo):
    """Serializa un tipo de menú."""
    return {"id": tipo.id, "nombre": tipo.nombre}


def _serializar_tipo_personal(tipo):
    """Serializa un tipo de personal."""
    return {
        "id": tipo.id,
        "nombre": tipo.nombre,
        "requiere_sector": bool(tipo.requiere_sector),
    }


@api_bp.get("/sectors")
@token_required
@api_permission_required("sector_index")
def listar_sectores():
    """Lista los sectores ordenados por nombre, activos salvo estado=todos."""
    estado = request.args.get("estado", "activo")
    if estado not in ESTADOS_SECTORES:
        return api_error(400, "Solicitud inválida")
    consulta = db.select(Sector).order_by(Sector.nombre)
    if estado != "todos":
        consulta = consulta.where(Sector.activo.is_(True))
    sectores = db.session.scalars(consulta).all()
    items = [_serializar_sector(sector) for sector in sectores]
    return jsonify({"items": items, "total": len(items)}), 200


@api_bp.get("/sectors/<int:sector_id>")
@token_required
@api_permission_required("sector_show")
def detalle_sector(sector_id):
    """Devuelve un sector por id, esté activo o no."""
    sector = db.session.get(Sector, sector_id)
    if sector is None:
        return api_error(404, "El recurso no existe")
    return jsonify(_serializar_sector_detalle(sector)), 200


@api_bp.get("/menu-types")
@token_required
@api_permission_required("tipo_menu_index")
def listar_tipos_menu():
    """Lista el catálogo completo de tipos de menú ordenado por id."""
    tipos = db.session.scalars(db.select(MenuType).order_by(MenuType.id)).all()
    items = [_serializar_tipo_menu(tipo) for tipo in tipos]
    return jsonify({"items": items, "total": len(items)}), 200


@api_bp.get("/personnel-types")
@token_required
@api_permission_required("tipo_personal_index")
def listar_tipos_personal():
    """Lista el catálogo completo de tipos de personal ordenado por id."""
    tipos = db.session.scalars(db.select(StaffType).order_by(StaffType.id)).all()
    items = [_serializar_tipo_personal(tipo) for tipo in tipos]
    return jsonify({"items": items, "total": len(items)}), 200


@api_bp.get("/configuration")
def leer_configuracion():
    """Devuelve ajustes generales sin requerir autenticación.

    Expone solo parámetros necesarios para las interfaces, de modo que el
    portal pueda consultar el modo mantenimiento antes del inicio de sesión.

    Returns:
        Respuesta JSON con los parámetros públicos y estado HTTP 200.

    Raises:
        No propaga errores de dominio; devuelve 500 si falta la configuración.
    """
    configuracion = obtener_configuracion_api()
    if configuracion is None:
        current_app.logger.error("Falta la fila de configuración del sistema.")
        return api_error(500, "Error interno del servidor")
    return jsonify(configuracion), 200
