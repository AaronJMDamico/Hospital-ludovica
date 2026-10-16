"""Controller para actualizar personal."""

from flask import flash, redirect, render_template, request, url_for

from app.controllers.staff import staff_bp
from app.database.models import Staff
from app.forms.staff.update import SIN_VALOR, StaffUpdateForm, load_choices
from app.utils.decorators import permission_required


@staff_bp.route("/<int:staff_id>/editar", methods=["GET", "POST"])
@permission_required("personal_update")
def update(staff_id):
    """Actualiza cualquier dato del personal, excepto id y fecha de creación."""
    staff = Staff.obtener(staff_id)
    if not staff:
        flash("Personal no encontrado.", "danger")
        return redirect(url_for("staff.index"))

    form = StaffUpdateForm()
    load_choices(form, staff)

    # Pre-rellenar el formulario con los datos actuales.
    if request.method == "GET":
        form.nombre.data = staff.nombre
        form.apellido.data = staff.apellido
        form.dni.data = staff.dni
        form.tipo_personal_id.data = staff.tipo_personal_id
        form.tipo_menu_id.data = staff.tipo_menu_id
        form.sector_id.data = staff.sector_id or SIN_VALOR
        form.usuario_id.data = staff.usuario_id or SIN_VALOR
        form.activo.data = int(staff.activo)

    form_valid = form.validate_on_submit()

    if form.is_submitted():
        dni_data = (form.dni.data or "").strip()
        if dni_data and Staff.dni_en_uso(dni_data, excluir_id=staff.id):
            form.dni.errors.append("El DNI ya está registrado por otro miembro del personal.")

        if form.usuario_id.data and Staff.usuario_en_uso(form.usuario_id.data, excluir_id=staff.id):
            form.usuario_id.errors.append("Ese usuario ya está asociado a otra persona.")

        hay_errores = any(field.errors for field in form)
        if not form_valid or hay_errores:
            return render_template("staff/update.html", form=form, staff=staff)

        try:
            staff.actualizar(
                nombre=form.nombre.data,
                apellido=form.apellido.data,
                dni=form.dni.data,
                tipo_personal_id=form.tipo_personal_id.data,
                tipo_menu_id=form.tipo_menu_id.data,
                sector_id=form.sector_id.data,
                usuario_id=form.usuario_id.data,
                activo=form.activo.data,
            )
        except Exception:
            flash("No fue posible actualizar el personal. Error interno.", "danger")
            return render_template("staff/update.html", form=form, staff=staff)

        flash("Personal actualizado correctamente.", "success")
        return redirect(url_for("staff.index"))

    return render_template("staff/update.html", form=form, staff=staff)
