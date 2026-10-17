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

def mensajes_error_pedido(error):
    """Textos para mostrar de un ErrorPedido, resumiendo listas largas."""
    textos = [error.mensaje]
    for detalle in (error.detalles or {}).values():
        if isinstance(detalle, str):
            textos.append(detalle)
            continue
        items = list(map(str, detalle))
        textos.append(
            ", ".join(items)
            if len(items) <= 3
            else f"{len(items)} fechas entre {items[0]} y {items[-1]}"
        )
    return textos