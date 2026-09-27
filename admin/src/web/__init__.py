from flask import Flask, render_template
from flask import abort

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

    app.register_error_handler(404, errores.not_found)
    app.register_error_handler(401, errores.not_auth)
    app.register_error_handler(500, errores.internal)

    return app
