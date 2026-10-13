"""Controladores de inicio y perfil."""

from flask import Blueprint, render_template


home_bp = Blueprint("home", __name__)
profile_bp = Blueprint("profile", __name__, url_prefix="/perfil")


@home_bp.get("/")
def index():
    return render_template("home.html")


@profile_bp.get("/")
def index():
    return render_template("profile.html")
