"""Reglas de negocio para crear, asignar roles y bloquear usuarios."""
from app.database.models import Role, Sector, User

ROL_ADMIN = "Administrador"
ROL_JEFE = "Jefe de Servicio"


class ReglaError(Exception):
    """Se intentó una operación que viola una regla de negocio."""

    def __init__(self, mensaje: str, campo: str | None = None):
        super().__init__(mensaje)
        self.campo = campo


def _sector_para_rol(rol, sector_id):
    """Devuelve el sector_id que corresponde al rol, validando las reglas.

    Solo el Jefe de Servicio tiene sector; para el resto devuelve ``None``.
    """
    if rol.nombre != ROL_JEFE:
        return None
    sector = Sector.find_by_id(sector_id) if sector_id else None
    if sector is None:
        raise ReglaError("Un Jefe de Servicio debe tener un sector.")
    if not sector.activo:
        raise ReglaError("No se puede asociar un usuario a un sector inactivo.")
    return sector.id


def aplicar_rol(usuario, rol_id, sector_id=None):
    """Aplica un rol y sus reglas al usuario sin confirmar la transacción."""
    rol = Role.find_by_id(rol_id)
    if rol is None:
        raise ReglaError("El rol indicado no existe.")

    # No dejar el sistema sin Administradores activos
    if usuario.rol.nombre == ROL_ADMIN and rol.nombre != ROL_ADMIN:
        if User.count_active_by_role(ROL_ADMIN) <= 1:
            raise ReglaError("No se puede quitar el rol al último Administrador.")

    usuario.sector_id = _sector_para_rol(rol, sector_id)
    usuario.rol_id = rol.id
    return rol


def asignar_rol(usuario, rol_id, sector_id=None):
    """Asigna un rol y confirma los cambios."""
    aplicar_rol(usuario, rol_id, sector_id)
    usuario.save()


def validar_estado(rol, activo):
    """Impide desactivar cuentas Administrador, como en la operación de bloqueo."""
    if not activo and rol.nombre == ROL_ADMIN:
        raise ReglaError("Los usuarios Administrador no pueden ser desactivados.")


def crear_usuario(*, email, nombre, apellido, dni, password,
                  rol_id, sector_id, activo):
    """Crea un usuario aplicando las reglas de negocio.

    Lanza ``ReglaError`` si alguna regla no se cumple.
    """
    email = (email or "").strip().lower()
    nombre = (nombre or "").strip()
    apellido = (apellido or "").strip()
    dni = (dni or "").strip()

    if User.find_by_email(email):
        raise ReglaError("El email ya está registrado.", campo="email")
    if User.find_by_dni(dni):
        raise ReglaError("El DNI ya está registrado.", campo="dni")

    rol = Role.find_by_id(rol_id)
    if rol is None:
        raise ReglaError("El rol seleccionado no existe.", campo="rol_id")

    sector_id = _sector_para_rol(rol, sector_id)
    validar_estado(rol, activo)

    return User.create(
        email=email,
        nombre=nombre,
        apellido=apellido,
        dni=dni,
        password=password,
        rol_id=rol.id,
        sector_id=sector_id,
        activo=activo,
    )

def actualizar_usuario(usuario, *, email, nombre, apellido, dni, password,
                       rol_id, sector_id, activo):
    """Actualiza los datos de un usuario aplicando las reglas de negocio.

    Lanza ``ReglaError`` si alguna regla no se cumple. No modifica al
    usuario hasta que todas las validaciones pasaron.
    """
    email = (email or "").strip().lower()
    nombre = (nombre or "").strip()
    apellido = (apellido or "").strip()
    dni = (dni or "").strip()

    duenio_email = User.find_by_email(email)
    if duenio_email and duenio_email.id != usuario.id:
        raise ReglaError("El email ya está registrado por otro usuario.", campo="email")
    duenio_dni = User.find_by_dni(dni)
    if duenio_dni and duenio_dni.id != usuario.id:
        raise ReglaError("El DNI ya está registrado por otro usuario.", campo="dni")

    rol = Role.find_by_id(rol_id)
    if rol is None:
        raise ReglaError("El rol seleccionado no existe.", campo="rol_id")
    validar_estado(rol, activo)

    aplicar_rol(usuario, rol_id, sector_id)

    usuario.email = email
    usuario.nombre = nombre
    usuario.apellido = apellido
    usuario.dni = dni
    usuario.activo = activo
    if password and password.strip():
        usuario.set_password(password)

    usuario.save()

def bloquear(usuario):
    """Bloquea (desactiva) a un usuario. El Administrador no es bloqueable."""
    validar_estado(usuario.rol, False)
    usuario.activo = False
    usuario.save()


def desbloquear(usuario):
    """Reactiva a un usuario bloqueado."""
    usuario.activo = True
    usuario.save()


def eliminar_usuario(usuario):
    """Elimina usuarios sin operaciones asociadas y conserva el último admin."""
    if usuario.rol.nombre == ROL_ADMIN and usuario.activo:
        if User.count_active_by_role(ROL_ADMIN) <= 1:
            raise ReglaError("No se puede eliminar al último Administrador activo.")

    encontradas = usuario.associations()
    if encontradas:
        detalle = ", ".join(encontradas)
        raise ReglaError(
            f"No se puede eliminar el usuario: tiene {detalle} asociados. "
            "Debe desactivarlo mediante la opción de bloqueo."
        )

    usuario.delete()