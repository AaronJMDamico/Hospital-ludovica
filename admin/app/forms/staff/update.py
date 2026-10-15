"""Formulario de actualización de personal."""
from flask_wtf import FlaskForm
from sqlalchemy import or_
from wtforms import SelectField, StringField
from wtforms.validators import DataRequired, Length, Regexp

from app.database.models import MenuType, Sector, Staff, StaffType, User
from app.forms.staff.validators import (  # ajustá la ruta al módulo real de validators.py
    NOMBRE_MAX, NOMBRE_MIN, NOMBRE_REGEX, clean_text,
)
from app.extensions import db

SIN_VALOR = 0  # Valor del <select> para "sin sector" / "sin usuario".


class StaffUpdateForm(FlaskForm):
    """Permite modificar cualquier atributo del personal salvo id y fecha de creación."""

    nombre = StringField(
        "Nombre",
        filters=[clean_text],
        validators=[
            DataRequired(message="El nombre es obligatorio."),
            Length(min=NOMBRE_MIN, max=NOMBRE_MAX,
                   message=f"El nombre debe tener entre {NOMBRE_MIN} y {NOMBRE_MAX} caracteres."),
            Regexp(NOMBRE_REGEX,
                   message="El nombre solo puede contener letras, espacios, guiones y apóstrofes."),
        ])
    apellido = StringField(
        "Apellido",
        filters=[clean_text],
        validators=[
            DataRequired(message="El apellido es obligatorio."),
            Length(min=NOMBRE_MIN, max=NOMBRE_MAX,
                   message=f"El apellido debe tener entre {NOMBRE_MIN} y {NOMBRE_MAX} caracteres."),
            Regexp(NOMBRE_REGEX,
                   message="El apellido solo puede contener letras, espacios, guiones y apóstrofes."),
        ])

    dni = StringField(
        "DNI", validators=[DataRequired(message="El DNI es obligatorio."),
                           Regexp(r"^\d{7,8}$",
                                  message="El DNI debe tener 7 u 8 dígitos numéricos.")])
    tipo_personal_id = SelectField("Tipo de personal", coerce=int)
    tipo_menu_id = SelectField("Tipo de menú", coerce=int)
    sector_id = SelectField("Sector", coerce=int)
    usuario_id = SelectField("Usuario asociado", coerce=int)
    activo = SelectField("Estado", coerce=int,
                         choices=[(1, "Activo"), (0, "Inactivo")])


def load_choices(form, staff):
    """Carga las opciones de los selects según el estado actual del personal."""
    tipos = db.session.scalars(db.select(StaffType).order_by(StaffType.nombre)).all()
    menus = db.session.scalars(db.select(MenuType).order_by(MenuType.nombre)).all()
    sectores = db.session.scalars(
        db.select(Sector)
        .where(or_(Sector.activo.is_(True), Sector.id == staff.sector_id))
        .order_by(Sector.nombre)
    ).all()
    # Solo usuarios libres (sin personal asociado) o el que ya tiene esta persona.
    usuarios = db.session.scalars(
        db.select(User)
        .outerjoin(Staff, Staff.usuario_id == User.id)
        .where(or_(Staff.id.is_(None), Staff.id == staff.id))
        .order_by(User.apellido, User.nombre)
    ).all()

    form.tipo_personal_id.choices = [(t.id, t.nombre) for t in tipos]
    form.tipo_menu_id.choices = [(m.id, m.nombre) for m in menus]
    form.sector_id.choices = [(SIN_VALOR, "No aplica")] + [
        (s.id, s.nombre + ("" if s.activo else " (inactivo)")) for s in sectores]
    form.usuario_id.choices = [(SIN_VALOR, "Sin usuario")] + [
        (u.id, f"{u.apellido}, {u.nombre} ({u.email})") for u in usuarios]
