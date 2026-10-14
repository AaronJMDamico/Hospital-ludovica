"""Paginación común a todos los listados, según los ajustes del sistema."""
from app.extensions import db
from app.services.settings.configuration import obtener_ajustes


def paginate(select_stmt):
    """Pagina una consulta con ``items_por_pagina``; el número de página sale de ?page=."""
    per_page = obtener_ajustes().items_por_pagina
    return db.paginate(select_stmt, per_page=per_page, error_out=False)
