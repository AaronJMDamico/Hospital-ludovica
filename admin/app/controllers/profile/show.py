from flask import render_template

from app.controllers.profile import profile_bp


@profile_bp.get("/")
def index():
    return render_template("profile.html")
