"""Carga de opciones dinámicas para los formularios de usuarios."""
from app.database.models import Role
from app.database.models import Sector

def load_choices(form):
    """Funciones auxiliares compartidas por los controladores de usuarios.
    Carga en el form las opciones de rol y sector desde la base."""

    form.rol_id.choices = [(r.id, r.nombre) for r in Role.all()]
    form.sector_id.choices = [(0, "— Sin sector —")] + [
        (s.id, s.nombre) for s in Sector.all_active()
    ]
