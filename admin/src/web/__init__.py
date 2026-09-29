from flask import Flask, render_template, abort, request, redirect, url_for, session, g

from app.database.models import User
from app.extensions import db
from src.web.handler import errores

PUBLIC_ENDPOINTS = {"loginController.login", "loginController.logout", "static"}
from web.handler import errores
from app.database.extensions import db, migrate
from app.config import Config


def create_app(env="development", static_folder="../../static"):
    app = Flask(__name__, static_folder=static_folder)

    @app.route('/')
    def home():
        return render_template('home.html')

    @app.route('/500')  # Enlace para probar el error 500
    def forzar_500():
        abort(500)

    @app.route('/401')  # Enlace para probar el error 401
    def forzar_401():
        abort(401)

    @app.before_request
    def require_login():
        g.current_user = None
        endpoint = request.endpoint

        # Ruta inexistente: que responda el 404
        if endpoint is None:
            return None

        user_id = session.get("user_id")
        if user_id:
            user = db.session.get(User, user_id)
            if user and user.activo:
                g.current_user = user
            else:
                session.clear()  # usuario borrado o desactivado con sesión abierta

        # Ya autenticado y entra al login: mandarlo al inicio
        if g.current_user is not None:
            if endpoint == "loginController.login":
                return redirect(url_for("home"))
            return None

        # Sin sesión válida: solo rutas públicas
        if endpoint in PUBLIC_ENDPOINTS:
            return None

        abort(401)

    app.register_error_handler(404, errores.not_found)
    app.register_error_handler(401, errores.not_auth)
    app.register_error_handler(500, errores.internal)

    return app
