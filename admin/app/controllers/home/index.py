"""Controlador de la página de inicio del panel administrativo."""

from flask import render_template

from app.controllers.home import home_bp


@home_bp.get("/")
def index():
    """Renderiza la portada principal de la aplicación."""
    return render_template("home.html")