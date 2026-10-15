"""Reglas de negocio para asignar roles y bloquear usuarios."""
from app.database.models import (
    Authorization,
    Delivery,
    OperationHistory,
    Request,
    Role,
    Sector,
    Staff,
    User,
)
from app.extensions import db

ROL_ADMIN = "Administrador"
ROL_JEFE = "Jefe de Servicio"


class ReglaError(Exception):
    """Se intentó una operación que viola una regla de negocio."""


def aplicar_rol(usuario, rol_id, sector_id=None):
    """Aplica un rol y sus reglas al usuario sin confirmar la transacción."""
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
    return rol


def asignar_rol(usuario, rol_id, sector_id=None):
    """Asigna un rol y confirma los cambios."""
    aplicar_rol(usuario, rol_id, sector_id)
    db.session.commit()


def validar_estado(rol, activo):
    """Impide desactivar cuentas Administrador, como en la operación de bloqueo."""
    if not activo and rol.nombre == ROL_ADMIN:
        raise ReglaError("Los usuarios Administrador no pueden ser desactivados.")


def bloquear(usuario):
    """Bloquea (desactiva) a un usuario. El Administrador no es bloqueable."""
    validar_estado(usuario.rol, False)
    usuario.activo = False
    db.session.commit()


def desbloquear(usuario):
    """Reactiva a un usuario bloqueado."""
    usuario.activo = True
    db.session.commit()


def eliminar_usuario(usuario):
    """Elimina usuarios sin operaciones asociadas y conserva el último admin."""
    if usuario.rol.nombre == ROL_ADMIN and usuario.activo:
        admins_activos = db.session.scalar(
            db.select(db.func.count(User.id))
            .join(Role, User.rol_id == Role.id)
            .where(Role.nombre == ROL_ADMIN, User.activo.is_(True))
        )
        if admins_activos <= 1:
            raise ReglaError("No se puede eliminar al último Administrador activo.")

    asociaciones = (
        (
            "pedidos creados",
            db.select(db.func.count(Request.id)).where(
                Request.creado_por_id == usuario.id
            ),
        ),
        (
            "pedidos modificados",
            db.select(db.func.count(Request.id)).where(
                Request.modificado_por_id == usuario.id
            ),
        ),
        (
            "autorizaciones",
            db.select(db.func.count(Authorization.id)).where(
                Authorization.usuario_id == usuario.id
            ),
        ),
        (
            "entregas",
            db.select(db.func.count(Delivery.id)).where(
                Delivery.usuario_id == usuario.id
            ),
        ),
        (
            "operaciones de auditoría",
            db.select(db.func.count(OperationHistory.id)).where(
                OperationHistory.usuario_id == usuario.id
            ),
        ),
        (
            "un registro de personal vinculado",
            db.select(db.func.count(Staff.id)).where(
                Staff.usuario_id == usuario.id
            ),
        ),
    )
    encontradas = [
        nombre
        for nombre, query in asociaciones
        if db.session.scalar(query)
    ]
    if encontradas:
        detalle = ", ".join(encontradas)
        raise ReglaError(
            f"No se puede eliminar el usuario: tiene {detalle} asociados. "
            "Debe desactivarlo mediante la opción de bloqueo."
        )

    db.session.delete(usuario)
    db.session.commit()