"""Consultas de personal para la API."""

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.database.models import Delivery, MenuType, RequestDetail, Sector, Staff, StaffType
from app.extensions import db
from app.services.audit import registrar_operacion


def _coincide_tipo(tipo_personal, valor):
    if isinstance(valor, int):
        return tipo_personal.id == valor
    return db.func.lower(StaffType.nombre) == valor.lower()


def consulta_personal(filtros, sector_jefe=None):
    """Construye la consulta de personal aplicando filtros y alcance."""
    stmt = db.select(Staff).join(StaffType).options(
        joinedload(Staff.tipo_personal),
        joinedload(Staff.tipo_menu),
        joinedload(Staff.sector),
    )

    if filtros["dni"]:
        stmt = stmt.where(Staff.dni.contains(filtros["dni"], autoescape=True))
    if filtros["nombre"]:
        stmt = stmt.where(
            Staff.nombre.icontains(filtros["nombre"], autoescape=True)
        )
    if filtros["apellido"]:
        stmt = stmt.where(
            Staff.apellido.icontains(filtros["apellido"], autoescape=True)
        )
    for termino in filtros["q"].split():
        stmt = stmt.where(
            or_(
                Staff.nombre.icontains(termino, autoescape=True),
                Staff.apellido.icontains(termino, autoescape=True),
            )
        )
    if filtros["sector"] is not None:
        stmt = stmt.where(Staff.sector_id == filtros["sector"])
    if filtros["tipo_personal"] is not None:
        stmt = stmt.where(_coincide_tipo(StaffType, filtros["tipo_personal"]))
    if filtros["estado"] == "activo":
        stmt = stmt.where(Staff.activo.is_(True))
    elif filtros["estado"] == "inactivo":
        stmt = stmt.where(Staff.activo.is_(False))

    if sector_jefe is not None:
        stmt = stmt.where(
            db.or_(
                db.and_(
                    StaffType.requiere_sector.is_(True),
                    Staff.sector_id == sector_jefe,
                ),
                db.and_(
                    db.func.lower(StaffType.nombre) == "residente",
                    Staff.sector_id.is_(None),
                ),
            )
        )

    return stmt.order_by(Staff.apellido, Staff.nombre, Staff.id)


def consulta_personal_de_sector(sector_id, filtros):
    """Construye la consulta de personal asignado a un sector."""
    return consulta_personal(
        {**filtros, "sector": sector_id},
        sector_jefe=None,
    )


def obtener_personal(person_id):
    return db.session.scalar(
        db.select(Staff)
        .where(Staff.id == person_id)
        .options(
            joinedload(Staff.tipo_personal),
            joinedload(Staff.tipo_menu),
            joinedload(Staff.sector),
        )
    )


class ErrorPersonal(Exception):
    """Error de negocio de personal con código HTTP y detalles."""

    def __init__(self, codigo, mensaje, detalles=None):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def crear_personal(actor, datos, sector_jefe=None):
    """Crea una persona aplicando las reglas de alcance de la API."""
    tipo = db.session.get(StaffType, datos["tipo_personal_id"])
    menu = db.session.get(MenuType, datos["tipo_menu_id"])
    if tipo is None:
        raise ErrorPersonal(400, "El tipo de personal no existe.")
    if menu is None:
        raise ErrorPersonal(400, "El tipo de menú no existe.")

    if db.session.scalar(
        db.select(Staff).where(Staff.dni == datos["dni"])
    ) is not None:
        raise ErrorPersonal(409, "Ya existe una persona con ese DNI.")

    es_residente = tipo.nombre.casefold() == "residente"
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

    sector = db.session.get(Sector, sector_id) if sector_id is not None else None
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
        db.session.add(persona)
        db.session.flush()
        registrar_operacion(
            actor.id,
            "personal",
            persona.id,
            "crear",
            {
                "dni": persona.dni,
                "tipo_personal_id": persona.tipo_personal_id,
                "tipo_menu_id": persona.tipo_menu_id,
                "sector_id": persona.sector_id,
            },
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ErrorPersonal(409, "Ya existe una persona con ese DNI.")
    return persona


def actualizar_personal(actor, persona, datos, sector_jefe=None):
    """Actualiza una persona aplicando las reglas de alcance de la API."""
    tipo = db.session.get(StaffType, datos["tipo_personal_id"])
    menu = db.session.get(MenuType, datos["tipo_menu_id"])
    if tipo is None:
        raise ErrorPersonal(400, "El tipo de personal no existe.")
    if menu is None:
        raise ErrorPersonal(400, "El tipo de menú no existe.")

    duplicado = db.session.scalar(
        db.select(Staff).where(
            Staff.dni == datos["dni"],
            Staff.id != persona.id,
        )
    )
    if duplicado is not None:
        raise ErrorPersonal(409, "Ya existe una persona con ese DNI.")

    es_residente = tipo.nombre.casefold() == "residente"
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

    sector = db.session.get(Sector, sector_id) if sector_id is not None else None
    if sector_id is not None and sector is None:
        raise ErrorPersonal(400, "El sector no existe.")
    if sector is not None and not sector.activo:
        raise ErrorPersonal(400, "No se puede asignar personal a un sector inactivo.")

    anterior = {
        "dni": persona.dni,
        "nombre": persona.nombre,
        "apellido": persona.apellido,
        "tipo_personal_id": persona.tipo_personal_id,
        "tipo_menu_id": persona.tipo_menu_id,
        "sector_id": persona.sector_id,
    }
    persona.dni = datos["dni"]
    persona.nombre = datos["nombre"]
    persona.apellido = datos["apellido"]
    persona.tipo_personal_id = tipo.id
    persona.tipo_menu_id = menu.id
    persona.sector_id = sector_id

    try:
        db.session.flush()
        registrar_operacion(
            actor.id,
            "personal",
            persona.id,
            "modificar",
            {"anterior": anterior, "nuevo": {
                "dni": persona.dni,
                "nombre": persona.nombre,
                "apellido": persona.apellido,
                "tipo_personal_id": persona.tipo_personal_id,
                "tipo_menu_id": persona.tipo_menu_id,
                "sector_id": persona.sector_id,
            }},
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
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

    tiene_pedidos = db.session.scalar(
        db.select(db.exists().where(RequestDetail.persona_id == persona.id))
    )
    tiene_entregas = db.session.scalar(
        db.select(db.exists().where(Delivery.responsable_id == persona.id))
    )
    tiene_historial = bool(tiene_pedidos or tiene_entregas)
    accion = "desactivar" if tiene_historial else "eliminar"

    if tiene_historial:
        persona.activo = False
    else:
        db.session.delete(persona)

    try:
        db.session.flush()
        registrar_operacion(
            actor.id,
            "personal",
            persona.id,
            accion,
            {"tenia_historial": tiene_historial},
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ErrorPersonal(
            409,
            "No se puede eliminar la persona porque tiene registros asociados.",
        )
    return tiene_historial
