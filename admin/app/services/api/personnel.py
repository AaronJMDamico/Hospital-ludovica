"""Servicios y reglas de negocio de personal para la API."""

from sqlalchemy.exc import IntegrityError
from app.database.models import MenuType, Sector, Staff, StaffType
from app.utils.api.decorators import MENSAJE_PERMISO
from app.services.settings.site import get_items_per_page


class ErrorPersonal(Exception):
    """Error de negocio de personal con código HTTP y detalles."""

    def __init__(self, codigo, mensaje, detalles=None):
        """Inicializa el error con código HTTP, mensaje y detalles opcionales."""
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def listar_personal(filtros, *, sector_jefe=None):
    """Devuelve una página de personal aplicando filtros y alcance de sector."""
    por_pagina = filtros.get("por_pagina") or min(get_items_per_page(), 25)
    return Staff.paginar_api(
        {**filtros, "por_pagina": por_pagina}, sector_jefe=sector_jefe
    )


def listar_personal_de_sector(sector_id, filtros):
    """Devuelve una página del personal activo perteneciente al sector."""
    por_pagina = filtros.get("por_pagina") or min(get_items_per_page(), 25)
    filtros_sector = {
        **filtros,
        "sector": sector_id,
        "estado": "activo",
        "por_pagina": por_pagina,
    }
    return Staff.paginar_api(filtros_sector)


def obtener_personal(person_id):
    """Obtiene un miembro del personal por su ID con sus relaciones cargadas."""
    return Staff.obtener_con_relaciones(person_id)


def obtener_personal_con_alcance(person_id, sector_jefe=None):
    """Obtiene una persona por ID validando el alcance por sector del Jefe.

    Returns:
        La instancia ``Staff`` si existe y el actor tiene alcance, o ``None`` si no existe.

    Raises:
        ErrorPersonal: Con código 403 si el Jefe de Servicio no tiene alcance sobre la persona.
    """
    persona = obtener_personal(person_id)
    if persona is None or sector_jefe is None:
        return persona

    es_fijo_del_sector = (
        persona.tipo_personal.requiere_sector
        and persona.sector_id == sector_jefe
    )
    es_residente_sin_sector = (
        persona.tipo_personal.es_residente()
        and persona.sector_id is None
    )
    if not (es_fijo_del_sector or es_residente_sin_sector):
        raise ErrorPersonal(403, MENSAJE_PERMISO)
    return persona


def crear_personal(actor, datos, sector_jefe=None):
    """Crea una persona aplicando las reglas de alcance de la API."""
    tipo = StaffType.find_by_id(datos["tipo_personal_id"])
    menu = MenuType.find_by_id(datos["tipo_menu_id"])
    if tipo is None:
        raise ErrorPersonal(400, "El tipo de personal no existe.")
    if menu is None:
        raise ErrorPersonal(400, "El tipo de menú no existe.")

    if Staff.dni_en_uso(datos["dni"]):
        raise ErrorPersonal(409, "Ya existe una persona con ese DNI.")

    es_residente = tipo.es_residente()
    sector_id = datos.get("sector_id")
    if sector_jefe is not None:
        if es_residente:
            raise ErrorPersonal(
                403, "Un Jefe de Servicio no puede crear Residentes."
            )
        if sector_id is not None and sector_id != sector_jefe:
            raise ErrorPersonal(
                403, "Un Jefe de Servicio solo puede crear personal en su sector."
            )
        sector_id = sector_jefe

    if tipo.requiere_sector and sector_id is None:
        raise ErrorPersonal(400, "El personal fijo debe tener un sector asignado.")
    if not tipo.requiere_sector and sector_id is not None:
        raise ErrorPersonal(400, "Los Residentes no tienen sector asignado.")

    sector = Sector.find_by_id(sector_id) if sector_id is not None else None
    if sector_id is not None and sector is None:
        raise ErrorPersonal(400, "El sector no existe.")
    if sector is not None and not sector.activo:
        raise ErrorPersonal(400, "No se puede asignar personal a un sector inactivo.")

    persona = Staff(
        dni=datos["dni"],
        nombre=datos["nombre"],
        apellido=datos["apellido"],
        tipo_personal_id=tipo.id,
        tipo_menu_id=menu.id,
        sector_id=sector_id,
        activo=True,
    )
    try:
        persona.alta(actor.id)
    except IntegrityError:
        raise ErrorPersonal(409, "Ya existe una persona con ese DNI.")
    return persona


def actualizar_personal(actor, persona, datos, sector_jefe=None):
    """Actualiza una persona aplicando las reglas de alcance de la API."""
    tipo = StaffType.find_by_id(datos["tipo_personal_id"])
    menu = MenuType.find_by_id(datos["tipo_menu_id"])
    if tipo is None:
        raise ErrorPersonal(400, "El tipo de personal no existe.")
    if menu is None:
        raise ErrorPersonal(400, "El tipo de menú no existe.")

    if Staff.dni_en_uso(datos["dni"], excluir_id=persona.id):
        raise ErrorPersonal(409, "Ya existe una persona con ese DNI.")

    es_residente = tipo.es_residente()
    sector_id = datos.get("sector_id")
    if sector_jefe is not None:
        if persona.tipo_personal.nombre.casefold() != "personal fijo":
            raise ErrorPersonal(
                403, "Un Jefe de Servicio no puede modificar Residentes."
            )
        if persona.sector_id != sector_jefe:
            raise ErrorPersonal(403, "La persona está fuera de su sector.")
        if es_residente:
            raise ErrorPersonal(
                403, "Un Jefe de Servicio no puede convertir personal en Residente."
            )
        if sector_id != sector_jefe:
            raise ErrorPersonal(
                403, "Un Jefe de Servicio no puede trasladar personal de sector."
            )

    if tipo.requiere_sector and sector_id is None:
        raise ErrorPersonal(400, "El personal fijo debe tener un sector asignado.")
    if not tipo.requiere_sector and sector_id is not None:
        raise ErrorPersonal(400, "Los Residentes no tienen sector asignado.")

    sector = Sector.find_by_id(sector_id) if sector_id is not None else None
    if sector_id is not None and sector is None:
        raise ErrorPersonal(400, "El sector no existe.")
    if sector is not None and not sector.activo:
        raise ErrorPersonal(400, "No se puede asignar personal a un sector inactivo.")

    try:
        persona.actualizar(
            actor_id=actor.id,
            dni=datos["dni"],
            nombre=datos["nombre"],
            apellido=datos["apellido"],
            tipo_personal_id=tipo.id,
            tipo_menu_id=menu.id,
            sector_id=sector_id,
            usuario_id=persona.usuario_id,
            activo=persona.activo,
        )
    except IntegrityError:
        raise ErrorPersonal(409, "Ya existe una persona con ese DNI.")
    return persona


def eliminar_personal(actor, persona, sector_jefe=None):
    """Elimina o desactiva una persona según sus referencias históricas."""
    if sector_jefe is not None:
        if persona.tipo_personal.nombre.casefold() != "personal fijo":
            raise ErrorPersonal(
                403, "Un Jefe de Servicio solo puede operar sobre Personal Fijo."
            )
        if persona.sector_id != sector_jefe:
            raise ErrorPersonal(403, "La persona está fuera de su sector.")

    try:
        return persona.eliminar_o_desactivar(actor.id)
    except IntegrityError:
        raise ErrorPersonal(
            409,
            "No se puede eliminar la persona porque tiene registros asociados.",
        )