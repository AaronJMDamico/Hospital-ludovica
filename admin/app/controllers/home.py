"""Controlador de la página de inicio de la aplicación privada."""
from flask import Blueprint, redirect, render_template, url_for

from app.services.permissions import LOGIN_ENDPOINT, get_current_user

bp = Blueprint("home", __name__)


@bp.get("/")
def index():
    """Muestra el inicio a usuarios autenticados; al resto los manda al login."""
    user = get_current_user()
    if user is None:
        return redirect(url_for(LOGIN_ENDPOINT))
    return render_template("home.html", user=user)
