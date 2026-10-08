"""Consultas del listado de personal (búsqueda, filtros, orden y paginado)."""
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from app.database.models.catalogues import StaffType
from app.database.models.sector import Sector
from app.database.models.staff import Staff
from app.extensions import db

_COLUMNAS_ORDEN = {
    "apellido": (Staff.apellido, Staff.nombre),
    "dni": (Staff.dni,),
    "fecha": (Staff.fecha_creacion,),
}


def list_staff(filters, per_page):
    """Devuelve una página de personal según los filtros ya validados.

    Args:
        filters (dict): resultado de ``validate_staff_filters``.
        per_page (int): filas por página (parámetro general del sistema).

    Returns:
        flask_sqlalchemy.pagination.Pagination: página de resultados.
    """
    stmt = db.select(Staff).options(
        joinedload(Staff.tipo_personal),
        joinedload(Staff.tipo_menu),
        joinedload(Staff.sector),
    )

    if filters["dni"]:
        stmt = stmt.where(Staff.dni.contains(filters["dni"], autoescape=True))
    for termino in filters["q"].split():
        stmt = stmt.where(
            or_(
                Staff.nombre.icontains(termino, autoescape=True),
                Staff.apellido.icontains(termino, autoescape=True),
            )
        )
    if filters["sector_id"] is not None:
        stmt = stmt.where(Staff.sector_id == filters["sector_id"])
    if filters["tipo_personal_id"] is not None:
        stmt = stmt.where(Staff.tipo_personal_id == filters["tipo_personal_id"])
    if filters["estado"] == "activo":
        stmt = stmt.where(Staff.activo.is_(True))
    elif filters["estado"] == "inactivo":
        stmt = stmt.where(Staff.activo.is_(False))

    descendente = filters["dir"] == "desc"
    orden = [c.desc() if descendente else c.asc() for c in _COLUMNAS_ORDEN[filters["sort"]]]
    stmt = stmt.order_by(*orden, Staff.id)

    return db.paginate(stmt, page=filters["page"], per_page=per_page, error_out=False)


def get_filter_catalogs():
    """Devuelve los catálogos para los combos de filtro del listado.

    Los sectores incluyen los inactivos: puede haber personal histórico
    asociado a ellos.
    """
    return {
        "tipos_personal": db.session.scalars(
            db.select(StaffType).order_by(StaffType.nombre)
        ).all(),
        "sectores": db.session.scalars(db.select(Sector).order_by(Sector.nombre)).all(),
    }
