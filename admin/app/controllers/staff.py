"""Controlador del módulo de personal: alta manual e importación por CSV."""
from flask import (
    Blueprint,
    Response,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from app.forms.staff_filters import validate_staff_filters
from app.services.site_settings import get_items_per_page
from app.services.staff_listing import get_filter_catalogs, list_staff
from app.services.staff_service import (
    MAX_CSV_BYTES,
    build_csv_template,
    create_staff,
    get_form_catalogs,
    import_staff_csv,
)
from app.utils.decorators import permission_required

bp = Blueprint("staff", __name__, url_prefix="/admin/personal")
_PARAMS_FILTRO = ("dni", "q", "sector_id", "tipo_personal_id", "estado", "sort", "dir")


@bp.route("/nuevo", methods=["GET", "POST"])
@permission_required("personal_new")
def new():
    """Muestra el formulario de alta de personal y procesa su envío."""
    form, errors = {}, {}
    if request.method == "POST":
        form = request.form.to_dict()
        staff, errors = create_staff(form, g.current_user.id)
        if not errors:
            flash(
                f"Se registró a {staff.apellido}, {staff.nombre} correctamente.",
                "success",
            )
            return redirect(url_for("staff.new"))
        flash("Revisá los datos ingresados: hay campos con errores.", "danger")
    return render_template(
        "staff/new.html", form=form, errors=errors, **get_form_catalogs()
    )


@bp.route("/importar", methods=["GET", "POST"])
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


@bp.get("/plantilla-csv")
@permission_required("personal_new")
def download_csv_template():
    """Descarga un CSV de ejemplo con el formato esperado."""
    return Response(
        build_csv_template(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=plantilla_personal.csv"},
    )

@bp.get("/")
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