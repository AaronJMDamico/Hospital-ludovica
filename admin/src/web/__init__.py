import math
import os
from datetime import timedelta

from flask import Flask, g, redirect, render_template, request, session, url_for

from app.config import config as app_configs, obtener_secret_key_produccion
from app.extensions import db, migrate, csrf, session as server_session
from app.database.models import User
from app.database.models.configuration import Configuration
from app.controllers.api import api_bp
from app.controllers.auth.login import login_bp
from app.controllers.home import home_bp
from app.controllers.profile import profile_bp
from app.controllers.catalogs.menu_types import menu_types_bp
from app.controllers.requests import requests_bp
from app.controllers.sectors.sectors import sectors_bp
from app.controllers.settings import settings_bp
from app.controllers.staff import staff_bp
from app.controllers.catalogs.staff_types import staff_types_bp
from app.controllers.user import user_bp
from app.utils.api.cors import init_cors
from app.utils.api.errors import es_ruta_api

from src.web.handler.errores import register_error_handlers


# Endpoints accesibles sin sesión. Lo que no figure acá queda protegido.
PUBLIC_ENDPOINTS = {"loginController.login",
                    "loginController.logout", "static"}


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


def create_app(env="development", static_folder="../../static", test_config=None):
    app = Flask(__name__, static_folder=static_folder)
    try:
        app.config.from_object(app_configs[env])
    except KeyError:
        raise ValueError(f"Entorno de configuración desconocido: {env!r}.") from None

    secret_key = (
        os.environ.get("SECRET_KEY")
        or (
            obtener_secret_key_produccion()
            if env == "production"
            else app.config.get("SECRET_KEY")
        )
    )
    if not secret_key:
        raise ValueError(
            "No se encontró SECRET_KEY. Inyecta la variable SECRET_KEY o define "
            "SECRET_KEY_FILE con la ruta al archivo renderizado por Vault Agent."
        )

    database_url = (
        os.environ.get("DATABASE_URL")
        or os.environ.get("URL")
        or app.config.get("SQLALCHEMY_DATABASE_URI")
    )
    if not database_url:
        raise RuntimeError("Falta definir DATABASE_URL en esta terminal.")

    ttl_horas = _ttl_token_horas()

    app.config.update(
        SECRET_KEY=secret_key,
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        API_TOKEN_TTL_HOURS=ttl_horas,
        SESSION_TYPE="filesystem",
        SESSION_PERMANENT=True,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=app.config["SESSION_COOKIE_SECURE"],
    )
    app.config.update(test_config or {})
    db.init_app(app)
    migrate.init_app(app, db)
    server_session.init_app(app)
    init_cors(app)
    csrf.init_app(app)

    @app.cli.command("init-db")
    def init_db_command():
        """Crea las tablas definidas por los modelos registrados."""

        db.create_all()
        print("Tablas creadas correctamente.")

    @app.cli.command("seed")
    def seed_command():
        """Carga los datos iniciales del sistema."""
        from app.database.seeds import run_seeds

        run_seeds()

    @app.context_processor
    def inject_user():
        """Expone ``usuario`` (nombre y apellido) a todos los templates."""
        user = g.get("current_user")
        nombre = user.nombre if user else ""
        apellido = user.apellido if user else ""
        return {
            "usuario": {
                "nombre": nombre,
                "apellido": apellido,
                "nombre_completo": f"{nombre} {apellido}".strip() or "Usuario",
            }
        }

    @app.context_processor
    def inject_permissions():
        """Expone ``has_permission(nombre)`` a todos los templates Jinja."""
        def has_permission(nombre):
            user = g.get("current_user")
            return bool(user and user.has_permission(nombre))

        return {"has_permission": has_permission}

    @app.before_request
    def require_login():
        """Protege todas las rutas salvo las de ``PUBLIC_ENDPOINTS``."""
        g.current_user = None
        # Rutas de la API: públicas por ahora. La autenticación con token Bearer
        if es_ruta_api():
            return None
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

        # --- Modo mantenimiento ---
        # Pasan las rutas públicas y quien puede editar ajustes (para poder apagarlo).
        if endpoint not in PUBLIC_ENDPOINTS:
            config = Configuration.obtener()
            if (
                config is not None
                and config.sitio_en_mantenimiento
                and not (
                    g.current_user
                    and g.current_user.has_permission("configuracion_update")
                )
            ):
                return render_template(
                    "maintenance.html",
                    mensaje=config.mensaje_mantenimiento,
                    logueado=g.current_user is not None,
                ), 503

        # Ya autenticado y entra al login: mandarlo al inicio
        if g.current_user is not None:
            if endpoint == "loginController.login":
                return redirect(url_for("home.index"))
            return None

        # Sin sesión válida: solo rutas públicas
        if endpoint in PUBLIC_ENDPOINTS:
            return None

        return redirect(url_for("loginController.login"))

    @app.after_request
    def set_cache_headers(response):
        """Evita que el navegador guarde en caché las páginas de la aplicación."""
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
    csrf.exempt(api_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(requests_bp)

    # Registrar manejadores de errores
    register_error_handlers(app)

    return app
