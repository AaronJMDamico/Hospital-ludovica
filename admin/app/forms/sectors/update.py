"""Formulario de edición de sectores."""
from app.forms.sectors.create import SectorCreateForm


class SectorUpdateForm(SectorCreateForm):
    """Mismos campos que el alta. Existe como punto de extensión propio.

    La unicidad del nombre no se valida acá: la aplica el service
    excluyendo al propio sector.
    """