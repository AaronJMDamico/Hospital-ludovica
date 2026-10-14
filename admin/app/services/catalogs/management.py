"""CRUD de catálogos: tipos de menú y tipos de personal.

Sigue el patrón de ``app.services.settings``: excepción propia que hereda
de ``ReglaError``, validación completa antes de escribir, auditoría con
``registrar_operacion`` y commit dentro del servicio con rollback ante
error. Las referencias se chequean con consultas explícitas porque
SQLite (tests) no valida las FK por defecto.
"""
from app.database.models import (
    DeliveryDetail,
    MenuType,
    RequestDetail,
    Staff,
    StaffType,
)
from app.extensions import db
from app.services.audit import registrar_operacion
from app.services.users.management import ReglaError

PERMISO_MENU_NEW = "tipo_menu_new"
PERMISO_MENU_UPDATE = "tipo_menu_update"
PERMISO_MENU_DESTROY = "tipo_menu_destroy"
PERMISO_TIPO_PERSONAL_NEW = "tipo_personal_new"
PERMISO_TIPO_PERSONAL_UPDATE = "tipo_personal_update"
PERMISO_TIPO_PERSONAL_DESTROY = "tipo_personal_destroy"

MAX_NOMBRE = 50
# El tipo de personal de residentes rota entre sectores y es estructural:
# ni se borra ni se renombra. Se compara en minúsculas porque la unicidad
# de nombres también es case-insensitive.
RESIDENTE = "residente"


class CatalogosError(ReglaError):
    """Valor inválido, duplicado o borrado prohibido en un catálogo."""


class CatalogosPermisoError(ReglaError):
    """El usuario no tiene permiso para modificar el catálogo."""


def _exigir_permiso(actor, permiso):
    if actor is None or not actor.has_permission(permiso):
        raise CatalogosPermisoError(
            "No tiene permiso para modificar este catálogo.")


def _normalizar_nombre(nombre):
    if not isinstance(nombre, str):
        raise CatalogosError("El nombre debe ser texto.")
    nombre = nombre.strip()
    if not nombre:
        raise CatalogosError("El nombre no puede estar vacío.")
    if len(nombre) > MAX_NOMBRE:
        raise CatalogosError(
            f"El nombre no puede superar los {MAX_NOMBRE} caracteres.")
    return nombre


def _exigir_unico(modelo, nombre, excluir_id=None):
    """Unicidad case-insensitive (el lower() es portable a SQLite y Postgres)."""
    consulta = db.select(modelo).where(
        db.func.lower(modelo.nombre) == nombre.lower())
    if excluir_id is not None:
        consulta = consulta.where(modelo.id != excluir_id)
    if db.session.scalar(consulta) is not None:
        raise CatalogosError(
            f'Ya existe un registro con el nombre "{nombre}".')


def _exigir_booleano(valor, campo):
    if not isinstance(valor, bool):
        raise CatalogosError(f"El campo {campo} debe ser verdadero o falso.")
    return valor


def _guardar(actor, entidad, entidad_id, accion, detalle):
    try:
        registrar_operacion(actor.id, entidad, entidad_id, accion, detalle)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


def _referencias_tipo_menu(tipo_id):
    """Devuelve en qué módulos está en uso un tipo de menú."""
    usos = []
    if db.session.scalar(db.select(db.func.count(Staff.id)).where(
            Staff.tipo_menu_id == tipo_id)):
        usos.append("personal")
    if db.session.scalar(db.select(db.func.count(RequestDetail.id)).where(
            RequestDetail.tipo_menu_id == tipo_id)):
        usos.append("pedidos")
    if db.session.scalar(db.select(db.func.count(DeliveryDetail.id)).where(
            DeliveryDetail.tipo_menu_id == tipo_id)):
        usos.append("entregas")
    return usos


# ---------------------------------------------------------------------------
# Tipos de menú
# ---------------------------------------------------------------------------


def crear_tipo_menu(actor, nombre):
    """Crea un tipo de menú con el nombre validado."""
    _exigir_permiso(actor, PERMISO_MENU_NEW)
    nombre = _normalizar_nombre(nombre)
    _exigir_unico(MenuType, nombre)
    tipo = MenuType(nombre=nombre)
    db.session.add(tipo)
    db.session.flush()
    _guardar(actor, "tipo_menu", tipo.id, "crear", {"nombre": nombre})
    return tipo


def actualizar_tipo_menu(actor, tipo_id, nombre):
    """Renombra un tipo de menú existente."""
    _exigir_permiso(actor, PERMISO_MENU_UPDATE)
    tipo = db.session.get(MenuType, tipo_id)
    if tipo is None:
        raise CatalogosError("El tipo de menú indicado no existe.")
    nombre = _normalizar_nombre(nombre)
    _exigir_unico(MenuType, nombre, excluir_id=tipo.id)
    anterior = tipo.nombre
    if anterior == nombre:
        return tipo
    tipo.nombre = nombre
    _guardar(actor, "tipo_menu", tipo.id, "actualizar",
             {"nombre": {"anterior": anterior, "nuevo": nombre}})
    return tipo


def eliminar_tipo_menu(actor, tipo_id):
    """Elimina un tipo de menú sin referencias en personal, pedidos ni entregas."""
    _exigir_permiso(actor, PERMISO_MENU_DESTROY)
    tipo = db.session.get(MenuType, tipo_id)
    if tipo is None:
        raise CatalogosError("El tipo de menú indicado no existe.")
    usos = _referencias_tipo_menu(tipo.id)
    if usos:
        raise CatalogosError(
            "No se puede eliminar porque está en uso en: "
            + ", ".join(usos) + ".")
    nombre = tipo.nombre
    db.session.delete(tipo)
    _guardar(actor, "tipo_menu", tipo_id, "eliminar", {"nombre": nombre})


# ---------------------------------------------------------------------------
# Tipos de personal
# ---------------------------------------------------------------------------


def _es_residente(tipo):
    return tipo.nombre.strip().lower() == RESIDENTE


def crear_tipo_personal(actor, nombre, requiere_sector):
    """Crea un tipo de personal con nombre y flag validados."""
    _exigir_permiso(actor, PERMISO_TIPO_PERSONAL_NEW)
    nombre = _normalizar_nombre(nombre)
    requiere_sector = _exigir_booleano(requiere_sector, "requiere_sector")
    _exigir_unico(StaffType, nombre)
    tipo = StaffType(nombre=nombre, requiere_sector=requiere_sector)
    db.session.add(tipo)
    db.session.flush()
    _guardar(actor, "tipo_personal", tipo.id, "crear",
             {"nombre": nombre, "requiere_sector": requiere_sector})
    return tipo


def actualizar_tipo_personal(actor, tipo_id, nombre, requiere_sector):
    """Actualiza un tipo de personal. "Residente" es inmutable."""
    _exigir_permiso(actor, PERMISO_TIPO_PERSONAL_UPDATE)
    tipo = db.session.get(StaffType, tipo_id)
    if tipo is None:
        raise CatalogosError("El tipo de personal indicado no existe.")
    nombre = _normalizar_nombre(nombre)
    requiere_sector = _exigir_booleano(requiere_sector, "requiere_sector")
    _exigir_unico(StaffType, nombre, excluir_id=tipo.id)
    if _es_residente(tipo) and (
            nombre.lower() != RESIDENTE or requiere_sector != tipo.requiere_sector):
        raise CatalogosError(
            'El tipo de personal "Residente" no se puede modificar.')
    diffs = {}
    if tipo.nombre != nombre:
        diffs["nombre"] = {"anterior": tipo.nombre, "nuevo": nombre}
        tipo.nombre = nombre
    if tipo.requiere_sector != requiere_sector:
        diffs["requiere_sector"] = {
            "anterior": tipo.requiere_sector, "nuevo": requiere_sector}
        tipo.requiere_sector = requiere_sector
    if not diffs:
        return tipo
    _guardar(actor, "tipo_personal", tipo.id, "actualizar", diffs)
    return tipo


def eliminar_tipo_personal(actor, tipo_id):
    """Elimina un tipo de personal sin personal asociado. Nunca "Residente"."""
    _exigir_permiso(actor, PERMISO_TIPO_PERSONAL_DESTROY)
    tipo = db.session.get(StaffType, tipo_id)
    if tipo is None:
        raise CatalogosError("El tipo de personal indicado no existe.")
    if _es_residente(tipo):
        raise CatalogosError(
            'El tipo de personal "Residente" no se puede eliminar.')
    en_uso = db.session.scalar(db.select(db.func.count(Staff.id)).where(
        Staff.tipo_personal_id == tipo.id))
    if en_uso:
        raise CatalogosError(
            "No se puede eliminar porque está en uso en: personal.")
    nombre = tipo.nombre
    db.session.delete(tipo)
    _guardar(actor, "tipo_personal", tipo_id, "eliminar", {"nombre": nombre})
