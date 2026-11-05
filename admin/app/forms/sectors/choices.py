"""Carga de opciones dinámicas para los formularios de sectores."""
from app.services.sectors import management


def load_choices(form, sector_id=None):
    """Carga en el form los Jefes de Servicio asignables."""
    form.jefes.choices = [
        (j.id, f"{j.apellido}, {j.nombre}")
        for j in management.jefes_disponibles(sector_id)
    ]