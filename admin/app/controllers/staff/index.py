"""Controlador para el listado y filtrado de personal."""
from flask import request, render_template

from app.controllers.staff import staff_bp, _PARAMS_FILTRO
from app.forms.staff.filters import validate_staff_filters
from app.services.settings.site import get_items_per_page
from app.services.staff.listing import list_staff, get_filter_catalogs
from app.utils.decorators import permission_required


@staff_bp.get("/")
@permission_required("personal_index")
def index():
    """Lista el personal con búsqueda, filtros combinables, orden y paginado."""
    filters, errors = validate_staff_filters(request.args)
    pagination = list_staff(filters, get_items_per_page())
    # Filtros vigentes, para conservarlos en los enlaces de paginación.
    params = {k: filters[k] for k in _PARAMS_FILTRO if filters[k] not in ("", None)}
    return render_template(
        "staff/index.html",
        pagination=pagination,
        filters=filters,
        errors=errors,
        params=params,
        **get_filter_catalogs(),
    )
