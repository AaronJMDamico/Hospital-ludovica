from flask import abort, render_template
from sqlalchemy.orm import selectinload

from app.controllers.requests import requests_bp
from app.controllers.requests.create import _sector_jefe
from app.database.models import Sector, User
from app.extensions import db


@requests_bp.get("/sector")
def mi_sector():
    """Consulta la ficha del sector asociado al Jefe autenticado."""
    sector_id = _sector_jefe()
    sector = db.session.scalar(
        db.select(Sector)
        .where(Sector.id == sector_id)
        .options(selectinload(Sector.usuarios).joinedload(User.rol))
    )
    if sector is None:
        abort(404)
    jefes = [
        usuario
        for usuario in sector.usuarios
        if usuario.rol.nombre == "Jefe de Servicio"
    ]
    return render_template(
        "requests/sector.html",
        sector=sector,
        jefes=jefes,
    )
