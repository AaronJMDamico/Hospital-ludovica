"""Datos de contexto que necesita el formulario de pedidos."""
from app.services.api.requests import cupos_del_sector, personal_disponible
from app.utils.api.validators.requests import COMIDAS


def contexto_formulario(sector):
    """Personas, comidas, cupos y estado del sector para requests/form.html."""
    return {
        "personas": personal_disponible(sector.id),
        "comidas": COMIDAS,
        "cupos": cupos_del_sector(sector.id),
        "sector_activo": bool(sector.activo),
    }