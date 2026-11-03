"""Controlador para el alta individual de personal."""
from flask import request, g, flash, redirect, url_for, render_template

from app.controllers.staff import staff_bp

from app.services.staff.management import create_staff, get_form_catalogs
from app.utils.decorators import permission_required


@staff_bp.route("/nuevo", methods=["GET", "POST"])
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
        "staff/create.html", form=form, errors=errors, **get_form_catalogs()
    )
