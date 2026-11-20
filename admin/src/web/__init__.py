"""Crea y configura la instancia principal de la aplicación Flask."""
import math
import os

from flask import Flask, g, redirect, render_template, request, session, url_for
from flask_migrate import stamp, upgrade
from sqlalchemy import inspect

from app.config import config as app_configs
from app.controllers.api import api_bp
from app.controllers.auth.login import login_bp
from app.controllers.catalogs.menu_types import menu_types_bp
from app.controllers.catalogs.staff_types import staff_types_bp
from app.controllers.home import home_bp
from app.controllers.profile import profile_bp
from app.controllers.sectors import sectors_bp
from app.controllers.settings import settings_bp
from app.controllers.staff import staff_bp
from app.controllers.user import user_bp
from app.database.models import User
from app.database.models.configuration import Configuration
from app.database.seeds import run_seeds
from app.extensions import csrf, db, migrate, session as server_session
from app.utils.api.cors import init_cors
from app.utils.api.errors import es_ruta_api
from app.utils.logging import configure_logging
from src.web.handler.errores import register_error_handlers

# Endpoints accesibles sin sesión. Lo que no figure acá queda protegido.
PUBLIC_ENDPOINTS = {
    "loginController.login",
    "loginController.logout",
    "static",
}


def _inicializar_base_de_datos(app):
    """Aplica el esquema disponible y carga los datos iniciales idempotentes."""
    with app.app_context():
        tablas = set(inspect(db.engine).get_table_names())
        if "alembic_version" in tablas or not tablas:
            upgrade()
        else:
            # Adopta bases creadas previamente con init-db y completa tablas faltantes.
            db.create_all()
            stamp()

        run_seeds()


def _ttl_token_horas():
    """Lee el TTL de los tokens de la API desde el entorno, en horas."""
    crudo = os.environ.get("API_TOKEN_TTL_HOURS", "8")
    try:
        ttl = float(crudo.strip())
    except (AttributeError, ValueError):
        raise ValueError(
            "API_TOKEN_TTL_HOURS debe ser un número positivo de horas "
            f"(recibido: {crudo!r})."
        )
    if not math.isfinite(ttl) or ttl <= 0:
        raise ValueError(
            "API_TOKEN_TTL_HOURS debe ser un número positivo de horas "
            f"(recibido: {crudo!r})."
        )
    return ttl


def create_app(env="development", static_folder="../../static"):
    """Crea, configura y devuelve la instancia principal de la aplicación Flask.

    Args:
        env: Nombre del entorno de configuración a utilizar.
        static_folder: Ruta relativa hacia la carpeta de archivos estáticos.

    Returns:
        La instancia ``Flask`` con extensiones, blueprints y hooks registrados.
    """
    app = Flask(__name__, static_folder=static_folder)
    configure_logging(app)
    app.config.from_object(app_configs[env])
    app.config["API_TOKEN_TTL_HOURS"] = _ttl_token_horas()

    db.init_app(app)
    migrate.init_app(app, db)
    server_session.init_app(app)
    init_cors(app)
    csrf.init_app(app)
    _inicializar_base_de_datos(app)

    @app.cli.command("init-db")
    def init_db_command():
        """Crea las tablas definidas por los modelos registrados."""
        db.create_all()
        print("Tablas creadas correctamente.")

    @app.cli.command("seed")
    def seed_command():
        """Carga los datos iniciales del sistema."""
        run_seeds()

    @app.context_processor
    def inject_template_context():
        """Expone ``usuario`` y ``has_permission(nombre)`` a todos los templates Jinja."""
        user = g.get("current_user")
        nombre = user.nombre if user else ""
        apellido = user.apellido if user else ""

        def has_permission(permiso):
            """Indica si el usuario autenticado posee el permiso ``permiso``."""
            return bool(user and user.has_permission(permiso))

        return {
            "usuario": {
                "nombre": nombre,
                "apellido": apellido,
                "nombre_completo": f"{nombre} {apellido}".strip() or "Usuario",
            },
            "has_permission": has_permission,
        }

    @app.before_request
    def require_login():
        """Protege todas las rutas web salvo las de ``PUBLIC_ENDPOINTS``."""
        g.current_user = None
        if es_ruta_api():
            return None

        endpoint = request.endpoint
        if endpoint is None or endpoint == "static":
            return None

        user_id = session.get("user_id")
        if user_id:
            user = User.find_by_id(user_id)
            if user and user.activo and user.rol and user.rol.nombre == "Administrador":
                g.current_user = user
            else:
                session.clear()

        # Modo mantenimiento: pasan rutas públicas y quien puede editar ajustes.
        if endpoint not in PUBLIC_ENDPOINTS and not (
            g.current_user and g.current_user.has_permission("configuracion_update")
        ):
            config = Configuration.obtener()
            if config is not None and config.sitio_en_mantenimiento:
                return render_template(
                    "maintenance.html",
                    mensaje=config.mensaje_mantenimiento,
                    logueado=g.current_user is not None,
                ), 503

        if g.current_user is not None:
            if endpoint == "loginController.login":
                return redirect(url_for("home.index"))
            return None

        if endpoint in PUBLIC_ENDPOINTS:
            return None

        return redirect(url_for("loginController.login"))

    @app.after_request
    def set_cache_headers(response):
        """Evita que el navegador guarde en caché las páginas dinámicas."""
        if request.endpoint == "static":
            return response
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response

    app.register_blueprint(login_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(sectors_bp)
    app.register_blueprint(menu_types_bp)
    app.register_blueprint(staff_types_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(home_bp)
    app.register_blueprint(staff_bp)
    csrf.exempt(api_bp)
    app.register_blueprint(api_bp)

    register_error_handlers(app)

    return app