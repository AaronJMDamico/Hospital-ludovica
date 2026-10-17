"""Consultas del listado de personal (búsqueda, filtros, orden y paginado)."""
from app.database.models.catalogues import StaffType
from app.database.models.sector import Sector
from app.database.models.staff import Staff


def list_staff(filters, per_page):
    """Devuelve una página de personal según los filtros ya validados."""
    return Staff.listar(filters, per_page)


def get_filter_catalogs():
    """Catálogos para los combos de filtro (los sectores incluyen inactivos)."""
    return {
        "tipos_personal": StaffType.listar(),
        "sectores": Sector.all(),
    }