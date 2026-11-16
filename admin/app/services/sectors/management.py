"""Validaciones de dominio para administrar sectores."""
from app.database.models import Sector, User

# ----------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------

ROL_JEFE = "Jefe de Servicio"


# ----------------------------------------------------------------------
# Errores
# ----------------------------------------------------------------------

class SectorError(Exception):
    """La operación de sectores viola una regla de negocio."""


# ----------------------------------------------------------------------
# Consultas y helpers internos
# ----------------------------------------------------------------------

def jefes_disponibles(sector_id=None):
    """Jefes de Servicio que pueden asignarse al sector indicado."""
    return User.find_available_by_role(ROL_JEFE, sector_id)


def jefes_asignados(sector):
    """Usuarios con rol Jefe de Servicio asignados al sector."""
    return [u for u in sector.usuarios if u.rol.nombre == ROL_JEFE]


def obtener_sector_activo(sector_id):
    """Obtiene un sector existente y activo para una nueva asignación."""
    sector = Sector.find_by_id(sector_id)
    if sector is None:
        raise SectorError("El sector indicado no existe.")
    if not sector.activo:
        raise SectorError("No se puede utilizar un sector inactivo.")
    return sector


# ----------------------------------------------------------------------
# Validaciones
# ----------------------------------------------------------------------

def validar_datos(nombre, descripcion=None, activo=True, sector_id=None):
    """Valida y normaliza los campos del sector sin persistirlos."""
    if not isinstance(nombre, str) or not nombre.strip():
        raise SectorError("El nombre del sector es obligatorio.")
    nombre = nombre.strip()
    if len(nombre) > 120:
        raise SectorError("El nombre del sector no puede superar 120 caracteres.")

    if descripcion is not None and not isinstance(descripcion, str):
        raise SectorError("La descripción debe ser texto.")
    descripcion = descripcion.strip() if descripcion else None
    if descripcion and len(descripcion) > 255:
        raise SectorError("La descripción no puede superar 255 caracteres.")
    if not isinstance(activo, bool):
        raise SectorError("El estado del sector debe ser activo o inactivo.")

    if Sector.find_by_name(nombre, excluir_id=sector_id) is not None:
        raise SectorError("Ya existe un sector con ese nombre.")

    return {"nombre": nombre, "descripcion": descripcion, "activo": activo}


def validar_jefes(jefe_ids, sector_id=None, sector_activo=None):
    """Comprueba que los usuarios indicados sean jefes y puedan asignarse."""
    if jefe_ids is None:
        jefe_ids = []
    if not isinstance(jefe_ids, (list, tuple, set)):
        raise SectorError("La selección de jefes de servicio no es válida.")
    if any(
        not isinstance(user_id, int) or isinstance(user_id, bool)
        for user_id in jefe_ids
    ):
        raise SectorError("La selección de jefes de servicio no es válida.")

    sector = Sector.find_by_id(sector_id) if sector_id is not None else None
    if sector_id is not None and sector is None:
        raise SectorError("El sector indicado no existe.")

    ids = set(jefe_ids)
    usuarios = User.find_by_ids(ids)
    if ids - {usuario.id for usuario in usuarios}:
        raise SectorError("Uno o más usuarios seleccionados no existen.")

    nuevos_en_sector_inactivo = False
    for usuario in usuarios:
        if usuario.rol.nombre != ROL_JEFE:
            raise SectorError(
                f"El usuario {usuario.id} no tiene el rol Jefe de Servicio."
            )
        if usuario.sector_id is not None and usuario.sector_id != sector_id:
            raise SectorError(
                f"El usuario {usuario.id} ya está asociado a otro sector."
            )
        if sector is not None:
            estado_sector = sector.activo if sector_activo is None else sector_activo
            if not estado_sector and usuario.sector_id != sector.id:
                nuevos_en_sector_inactivo = True

    if nuevos_en_sector_inactivo:
        raise SectorError("No se pueden asignar jefes a un sector inactivo.")
    return usuarios


def validar_eliminable(sector):
    """Impide borrar sectores que tengan datos asociados o historial."""
    if sector.tiene_asociados():
        raise SectorError(
            "El sector tiene registros asociados; debe desactivarse en lugar de eliminarse."
        )


# ----------------------------------------------------------------------
# Alta y modificación
# ----------------------------------------------------------------------

def crear_sector(nombre, descripcion, activo, jefe_ids):
    """Crea el sector y asocia los jefes validados en una transacciÃ³n."""
    datos = validar_datos(nombre, descripcion, activo)
    jefes = validar_jefes(jefe_ids)
    if datos["nombre"].casefold() == Sector.NOMBRE_RESIDENTES.casefold() and jefes:
        raise SectorError("El sector Residentes no puede tener Jefes de Servicio asignados.")
    if not activo and jefes:
        raise SectorError("No se pueden asignar jefes a un sector inactivo.")
    return Sector.create(jefes=jefes, **datos)


def actualizar_sector(sector, nombre, descripcion, activo, jefe_ids):
    """Actualiza datos y asignaciones de un sector."""
    datos = validar_datos(nombre, descripcion, activo, sector.id)
    if sector.activo and not activo and sector.tiene_usuarios_activos():
        raise SectorError(
            "No se puede desactivar un sector con usuarios activos asignados."
        )
    jefes = validar_jefes(jefe_ids, sector.id, sector_activo=activo)
    es_residentes = (
        sector.es_residentes
        or datos["nombre"].casefold() == Sector.NOMBRE_RESIDENTES.casefold()
    )
    if es_residentes and jefes:
        raise SectorError(
            "El sector Residentes no puede tener Jefes de Servicio asignados."
        )

    nuevos_ids = {jefe.id for jefe in jefes}
    for usuario in jefes_asignados(sector):
        if usuario.id not in nuevos_ids:
            usuario.sector_id = None
    for jefe in jefes:
        jefe.sector_id = sector.id

    for campo, valor in datos.items():
        setattr(sector, campo, valor)
    sector.save()
    return sector


# ----------------------------------------------------------------------
# Baja
# ----------------------------------------------------------------------

def eliminar_sector(sector):
    """Elimina un sector solamente si no tiene registros asociados."""
    validar_eliminable(sector)
    sector.delete()