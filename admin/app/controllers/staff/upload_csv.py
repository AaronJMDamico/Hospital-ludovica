"""Controlador para la importación masiva de personal por CSV."""
from flask import request, flash, g, render_template

from app.controllers.staff import staff_bp
from app.services.staff.management import MAX_CSV_BYTES, import_staff_csv
from app.utils.decorators import permission_required


@staff_bp.route("/importar", methods=["GET", "POST"])
@permission_required("personal_new")
def import_csv():
    """Recibe un CSV de personal y muestra el resultado de la importación."""
    report = None
    if request.method == "POST":
        archivo = request.files.get("archivo")
        if archivo is None or not archivo.filename:
            flash("Seleccioná un archivo CSV para importar.", "warning")
        elif not archivo.filename.lower().endswith(".csv"):
            flash("El archivo debe tener extensión .csv.", "warning")
        else:
            raw = archivo.read(MAX_CSV_BYTES + 1)
            if len(raw) > MAX_CSV_BYTES:
                flash("El archivo supera el tamaño máximo de 2 MB.", "danger")
            else:
                report = import_staff_csv(raw, g.current_user.id)
    return render_template("staff/import.html", report=report)
