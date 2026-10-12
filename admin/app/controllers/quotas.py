"""Panel administrativo de cupos por sector y tipo de comida."""
from flask import Blueprint, abort, flash, g, redirect, render_template, url_for
from sqlalchemy.orm import joinedload

from app.database.models import FoodType, Quota, Sector
from app.extensions import db
from app.forms.quota import QuotaForm
from app.services.api.quotas import (
    CupoDuplicadoError,
    CuposError,
    consulta_cupos,
    crear_cupo,
    modificar_cupo,
)
from app.utils.decorators import permission_required
from app.utils.paginations import paginate

quotas_bp = Blueprint("quotas", __name__, url_prefix="/cupos")


def _require_admin():
    if g.current_user.rol.nombre != "Administrador":
        abort(403)


def _choices(form):
    """Carga opciones válidas para los selects del formulario."""
    sectores = db.session.scalars(
        db.select(Sector)
        .where(Sector.activo.is_(True))
        .order_by(Sector.nombre)
    ).all()
    comidas = db.session.scalars(
        db.select(FoodType).order_by(FoodType.nombre)
    ).all()
    form.sector_id.choices = [(0, "Seleccionar sector…")] + [
        (sector.id, sector.nombre) for sector in sectores
    ]
    form.tipo_comida_id.choices = [(0, "Seleccionar comida…")] + [
        (comida.id, comida.nombre) for comida in comidas
    ]


@quotas_bp.get("/")
@permission_required("cupo_index")
def index():
    _require_admin()
    pagina = paginate(
        consulta_cupos().options(
            joinedload(Quota.sector),
            joinedload(Quota.tipo_comida),
        )
    )
    return render_template("quotas/index.html", pagina=pagina)


@quotas_bp.route("/nuevo", methods=["GET", "POST"])
@permission_required("cupo_new")
def nuevo():
    _require_admin()
    form = QuotaForm()
    _choices(form)
    if form.validate_on_submit():
        try:
            crear_cupo(
                g.current_user,
                form.sector_id.data,
                form.tipo_comida_id.data,
                form.cantidad.data,
            )
        except CupoDuplicadoError as error:
            flash(str(error), "error")
        except CuposError as error:
            for mensaje in error.detalles.values():
                flash(mensaje, "error")
        else:
            flash("Cupo creado correctamente.", "success")
            return redirect(url_for("quotas.index"))
    return render_template("quotas/form.html", form=form, cupo=None)


@quotas_bp.route("/<int:cupo_id>/editar", methods=["GET", "POST"])
@permission_required("cupo_update")
def editar(cupo_id):
    _require_admin()
    cupo = db.get_or_404(
        Quota,
        cupo_id,
        options=[
            joinedload(Quota.sector),
            joinedload(Quota.tipo_comida),
        ],
    )
    form = QuotaForm(obj=cupo)
    _choices(form)
    if form.validate_on_submit():
        try:
            modificar_cupo(
                g.current_user,
                cupo,
                form.sector_id.data,
                form.tipo_comida_id.data,
                form.cantidad.data,
            )
        except CupoDuplicadoError as error:
            flash(str(error), "error")
        except CuposError as error:
            for mensaje in error.detalles.values():
                flash(mensaje, "error")
        else:
            flash("Cupo actualizado correctamente.", "success")
            return redirect(url_for("quotas.index"))
    return render_template("quotas/form.html", form=form, cupo=cupo)
