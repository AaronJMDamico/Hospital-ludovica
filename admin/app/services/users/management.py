"""Reglas de negocio para crear, actualizar, asignar roles, bloquear y eliminar usuarios."""
from app.database.models import Role, Sector, User

# ----------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------

ROL_ADMIN = "Administrador"
ROL_JEFE = "Jefe de Servicio"


# ----------------------------------------------------------------------
# Errores
# ----------------------------------------------------------------------

class ReglaError(Exception):
    """Se intentó una operación que viola una regla de negocio.

    ``campo`` es opcional: si se indica, el controlador puede mostrar el
    mensaje debajo de ese campo del formulario en lugar de un flash.
    """

    def __init__(self, mensaje: str, campo: str | None = None):
        """Inicializa la excepción con el mensaje y el campo afectado opcional."""
        super().__init__(mensaje)
        self.campo = campo


# ----------------------------------------------------------------------
# Validaciones y helpers internos
# ----------------------------------------------------------------------

def validar_estado(rol: Role, activo: bool) -> None:
    """Impide desactivar cuentas Administrador, como en la operación de bloqueo."""
    if not activo and rol.nombre == ROL_ADMIN:
        raise ReglaError("Los usuarios Administrador no pueden ser desactivados.")


def _sector_para_rol(rol: Role, sector_id: int | None) -> int | None:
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
    if sector.es_residentes:
        raise ReglaError(
            "No se puede asignar un Jefe de Servicio al sector Residentes."
        )
    return sector.id


# ----------------------------------------------------------------------
# Alta y modificación
# ----------------------------------------------------------------------

def crear_usuario(*, email, nombre, apellido, dni, password,
                  rol_id, sector_id, activo) -> User:
    """Crea un usuario aplicando las reglas de negocio.

    Normaliza los datos, verifica que el email y el DNI no estén en uso y
    que el rol y el sector sean válidos. Lanza ``ReglaError`` si alguna
    regla no se cumple.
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


def actualizar_usuario(usuario: User, *, email, nombre, apellido, dni, password,
                       rol_id, sector_id, activo) -> None:
    """Actualiza los datos de un usuario aplicando las reglas de negocio.

    Lanza ``ReglaError`` si alguna regla no se cumple. No modifica al
    usuario hasta que todas las validaciones pasaron. Si ``password`` viene
    vacío, la contraseña actual se conserva.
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


# ----------------------------------------------------------------------
# Roles
# ----------------------------------------------------------------------

def aplicar_rol(usuario: User, rol_id: int, sector_id: int | None = None) -> Role:
    """Aplica un rol y sus reglas al usuario sin confirmar la transacción.

    Impide quitarle el rol al último Administrador y exige un sector válido
    para el Jefe de Servicio.
    """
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


def asignar_rol(usuario: User, rol_id: int, sector_id: int | None = None) -> None:
    """Asigna un rol y confirma los cambios."""
    aplicar_rol(usuario, rol_id, sector_id)
    usuario.save()


# ----------------------------------------------------------------------
# Bloqueo
# ----------------------------------------------------------------------

def bloquear(usuario: User) -> None:
    """Bloquea (desactiva) a un usuario. El Administrador no es bloqueable."""
    validar_estado(usuario.rol, False)
    usuario.activo = False
    usuario.save()


def desbloquear(usuario: User) -> None:
    """Reactiva a un usuario bloqueado."""
    usuario.activo = True
    usuario.save()


# ----------------------------------------------------------------------
# Baja
# ----------------------------------------------------------------------

def eliminar_usuario(usuario: User) -> None:
    """Elimina usuarios sin operaciones asociadas y conserva el último admin.

    Lanza ``ReglaError`` si es el último Administrador activo o si el
    usuario tiene registros asociados (en ese caso debe bloquearse).
    """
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
