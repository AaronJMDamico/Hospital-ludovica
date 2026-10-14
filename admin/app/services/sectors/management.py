"""Validaciones de dominio para administrar sectores."""
from app.database.models import Sector, User
from app.extensions import db

ROL_JEFE = "Jefe de Servicio"


class SectorError(Exception):
    """La operación de sectores viola una regla de negocio."""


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

    nombre_normalizado = nombre.casefold()
    duplicado = next(
        (
            sector
            for sector in db.session.scalars(db.select(Sector))
            if sector.id != sector_id
            and sector.nombre.strip().casefold() == nombre_normalizado
        ),
        None,
    )
    if duplicado is not None:
        raise SectorError("Ya existe un sector con ese nombre.")

    return {
        "nombre": nombre,
        "descripcion": descripcion,
        "activo": activo,
    }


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

    sector = db.session.get(Sector, sector_id) if sector_id is not None else None
    if sector_id is not None and sector is None:
        raise SectorError("El sector indicado no existe.")

    ids = set(jefe_ids)
    usuarios = (
        db.session.scalars(db.select(User).where(User.id.in_(ids))).all()
        if ids
        else []
    )
    encontrados = {usuario.id: usuario for usuario in usuarios}
    faltantes = ids - encontrados.keys()
    if faltantes:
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
            estado_sector = (
                sector.activo if sector_activo is None else sector_activo
            )
            if not estado_sector and usuario.sector_id != sector.id:
                nuevos_en_sector_inactivo = True

    if nuevos_en_sector_inactivo:
        raise SectorError("No se pueden asignar jefes a un sector inactivo.")
    return usuarios


def crear_sector(nombre, descripcion, activo, jefe_ids):
    """Crea el sector y asocia los jefes validados en una transacción."""
    datos = validar_datos(nombre, descripcion, activo)
    jefes = validar_jefes(jefe_ids)
    if not activo and jefes:
        raise SectorError("No se pueden asignar jefes a un sector inactivo.")
    sector = Sector(**datos)
    db.session.add(sector)
    db.session.flush()
    for jefe in jefes:
        jefe.sector_id = sector.id
    db.session.commit()
    return sector


def actualizar_sector(sector, nombre, descripcion, activo, jefe_ids):
    """Actualiza datos y asignaciones de un sector."""
    datos = validar_datos(nombre, descripcion, activo, sector.id)
    if sector.activo and not activo:
        usuarios_activos = db.session.scalar(
            db.select(db.func.count(User.id)).where(
                User.sector_id == sector.id,
                User.activo.is_(True),
            )
        )
        if usuarios_activos:
            raise SectorError(
                "No se puede desactivar un sector con usuarios activos asignados."
            )
    jefes = validar_jefes(jefe_ids, sector.id, sector_activo=activo)

    asignados = [
        usuario
        for usuario in sector.usuarios
        if usuario.rol.nombre == ROL_JEFE
    ]
    nuevos_ids = {jefe.id for jefe in jefes}
    for usuario in asignados:
        if usuario.id not in nuevos_ids:
            usuario.sector_id = None
    for jefe in jefes:
        jefe.sector_id = sector.id

    for campo, valor in datos.items():
        setattr(sector, campo, valor)
    db.session.commit()
    return sector


def obtener_sector_activo(sector_id):
    """Obtiene un sector existente y activo para una nueva asignación."""
    sector = db.session.get(Sector, sector_id)
    if sector is None:
        raise SectorError("El sector indicado no existe.")
    if not sector.activo:
        raise SectorError("No se puede utilizar un sector inactivo.")
    return sector


def validar_eliminable(sector):
    """Impide borrar sectores que tengan datos asociados o historial."""
    if (
        sector.usuarios
        or sector.personal
        or sector.pedidos
        or sector.cupos
    ):
        raise SectorError(
            "El sector tiene registros asociados; debe desactivarse en lugar de eliminarse."
        )


def eliminar_sector(sector):
    """Elimina un sector solamente si no tiene registros asociados."""
    validar_eliminable(sector)
    db.session.delete(sector)
    db.session.commit()
