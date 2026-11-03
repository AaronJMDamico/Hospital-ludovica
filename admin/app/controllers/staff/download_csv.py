"""Controlador para la descarga de la plantilla CSV de personal."""
from flask import Response

from app.controllers.staff import staff_bp
from app.services.staff.management import build_csv_template
from app.utils.decorators import permission_required


@staff_bp.get("/plantilla-csv")
@permission_required("personal_new")
def download_csv_template():
    """Descarga un CSV de ejemplo con el formato esperado."""
    return Response(
        build_csv_template(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=plantilla_personal.csv"},
    )
