"""Controlador para visualizar el perfil del usuario autenticado."""

from flask import render_template

from app.controllers.profile import profile_bp


@profile_bp.get("/")
def index():
    """Renderiza la vista con los datos del perfil del usuario actual."""
    return render_template("profile.html")