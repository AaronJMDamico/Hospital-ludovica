"""Utilidades temporales que aplican la zona horaria del negocio."""

from datetime import datetime
from zoneinfo import ZoneInfo

ZONA_NEGOCIO = ZoneInfo("America/Argentina/Buenos_Aires")


def fecha_actual_del_negocio():
    """Devuelve la fecha actual según la zona horaria de Argentina."""
    return datetime.now(ZONA_NEGOCIO).date()
