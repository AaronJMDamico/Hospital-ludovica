from flask import render_template

from app.controllers.home import home_bp


@home_bp.get("/")
def index():
    return render_template("home.html")