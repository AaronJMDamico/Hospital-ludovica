"""Reglas de negocio para asignar roles y bloquear usuarios."""
from app.database.models import Role, Sector, User
from app.extensions import db

ROL_ADMIN = "Administrador"
ROL_JEFE = "Jefe de Servicio"


class ReglaError(Exception):
    """Se intentó una operación que viola una regla de negocio."""


def asignar_rol(usuario, rol_id, sector_id=None):
    """Asigna un rol al usuario aplicando las reglas de sector y de Administrador."""
    rol = db.session.get(Role, rol_id)
    if rol is None:
        raise ReglaError("El rol indicado no existe.")

    # No dejar el sistema sin Administradores activos
    if usuario.rol.nombre == ROL_ADMIN and rol.nombre != ROL_ADMIN:
        activos = db.session.scalar(
            db.select(db.func.count(User.id))
            .join(Role, User.rol_id == Role.id)
            .where(Role.nombre == ROL_ADMIN, User.activo.is_(True))
        )
        if activos <= 1:
            raise ReglaError("No se puede quitar el rol al último Administrador.")

    if rol.nombre == ROL_JEFE:
        sector = db.session.get(Sector, sector_id) if sector_id else None
        if sector is None:
            raise ReglaError("Un Jefe de Servicio debe tener un sector.")
        if not sector.activo:
            raise ReglaError("No se puede asociar un usuario a un sector inactivo.")
        usuario.sector_id = sector.id
    else:
        usuario.sector_id = None   # solo el Jefe de Servicio tiene sector

    usuario.rol_id = rol.id
    db.session.commit()


def bloquear(usuario):
    """Bloquea (desactiva) a un usuario. El Administrador no es bloqueable."""
    if usuario.rol.nombre == ROL_ADMIN:
        raise ReglaError("Los usuarios Administrador no pueden ser bloqueados.")
    usuario.activo = False
    db.session.commit()


def desbloquear(usuario):
    """Reactiva a un usuario bloqueado."""
    usuario.activo = True
    db.session.commit()