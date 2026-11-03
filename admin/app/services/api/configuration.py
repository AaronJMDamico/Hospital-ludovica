"""Preparación de parámetros generales que la API puede exponer al portal."""

from app.database.models.configuration import Configuration


def obtener_configuracion_api() -> dict | None:
    """Devuelve los parámetros públicos del sistema en formato JSON.

    Solo incluye ajustes requeridos por las interfaces y representa los
    horarios como texto ``HH:MM``. No expone identificadores ni datos de
    auditoría.

    Args:
        None.

    Returns:
        Diccionario con los parámetros públicos o ``None`` si falta el seed.

    Raises:
        No propaga errores de dominio.
    """
    configuracion = Configuration.obtener()
    if configuracion is None:
        return None

    return {
        "items_por_pagina": configuracion.items_por_pagina,
        "horario_desayuno_inicio": configuracion.horario_desayuno_inicio.isoformat(
            timespec="minutes"
        ),
        "horario_desayuno_fin": configuracion.horario_desayuno_fin.isoformat(
            timespec="minutes"
        ),
        "horario_almuerzo_inicio": configuracion.horario_almuerzo_inicio.isoformat(
            timespec="minutes"
        ),
        "horario_almuerzo_fin": configuracion.horario_almuerzo_fin.isoformat(
            timespec="minutes"
        ),
        "horario_merienda_inicio": configuracion.horario_merienda_inicio.isoformat(
            timespec="minutes"
        ),
        "horario_merienda_fin": configuracion.horario_merienda_fin.isoformat(
            timespec="minutes"
        ),
        "horario_cena_inicio": configuracion.horario_cena_inicio.isoformat(
            timespec="minutes"
        ),
        "horario_cena_fin": configuracion.horario_cena_fin.isoformat(
            timespec="minutes"
        ),
        "horario_corte": configuracion.horario_corte.isoformat(timespec="minutes"),
        "sitio_en_mantenimiento": configuracion.sitio_en_mantenimiento,
        "mensaje_mantenimiento": configuracion.mensaje_mantenimiento,
    }
