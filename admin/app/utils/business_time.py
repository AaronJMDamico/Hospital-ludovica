"""Utilidades temporales que aplican la zona horaria del negocio."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    ZONA_NEGOCIO = ZoneInfo("America/Argentina/Buenos_Aires")
except ZoneInfoNotFoundError:
    ZONA_NEGOCIO = timezone(timedelta(hours=-3), name="America/Argentina/Buenos_Aires")


def fecha_actual_del_negocio():
    """Devuelve la fecha actual según la zona horaria de Argentina."""
    return datetime.now(ZONA_NEGOCIO).date()


def rango_utc_del_dia(fecha: date) -> tuple[datetime, datetime]:
    """Convierte un día de negocio en un rango de fechas UTC sin zona.

    Args:
        fecha: Día interpretado en la zona horaria del negocio.

    Returns:
        Tupla con el inicio inclusivo y el final exclusivo en UTC, sin
        información de zona para compararla con columnas ``DateTime`` que
        almacenan instantes UTC sin zona.
    """
    inicio_local = datetime.combine(fecha, time.min, tzinfo=ZONA_NEGOCIO)
    fin_local = inicio_local + timedelta(days=1)
    return (
        inicio_local.astimezone(timezone.utc).replace(tzinfo=None),
        fin_local.astimezone(timezone.utc).replace(tzinfo=None),
    )