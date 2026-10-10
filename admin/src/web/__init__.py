import math
import os
from datetime import timedelta

from flask import Flask, Blueprint, abort, request, redirect, render_template, session, url_for, g

from app.utils.decorators import permission_required
from app.database.models.sector import Sector
from app.database.models import User
from app.controllers.auth.login import login_bp # Blueprint de login
from app.controllers.api import api_bp # Blueprint de la API
from app.controllers.user.block import block_bp # Blueprint de bloqueo de usuarios
from app.extensions import db, migrate, csrf, session as server_session
from app.utils.api_cors import init_cors
from app.utils.api_errors import es_ruta_api
from src.web.handler import errores
from src.web.handler.errores import register_error_handlers # Función para registrar manejadores de errores

PUBLIC_ENDPOINTS = {"loginController.login", "loginController.logout", "static"} # Endpoints accesibles sin sesión. Lo que no figure acá queda protegido.

users = Blueprint("users", __name__, url_prefix="/usuarios")
sectors = Blueprint("sectors", __name__, url_prefix="/sectores")
staff = Blueprint("staff", __name__, url_prefix="/personal")
menu_types = Blueprint("menu_types", __name__, url_prefix="/tipos-menu")
settings = Blueprint("settings", __name__, url_prefix="/configuracion")
profile = Blueprint("profile", __name__, url_prefix="/perfil")


@users.get("/")
@permission_required("usuario_index")
def index():
    return render_template("users/index.html")


@sectors.get("/")
@permission_required("sector_index")
def index():
    # Consulta los sectores en orden y los entrega a la plantilla.
    sectores = Sector.query.order_by(Sector.nombre).all()
    return render_template("sectors/index.html", sectores=sectores)


@staff.get("/")
@permission_required("personal_index")
def index():
    return render_template("staff/index.html")


@menu_types.get("/")
@permission_required("tipo_menu_index")
def index():
    return render_template("menu_types/index.html")


@settings.get("/")
@permission_required("configuracion_show")
def index():
    return render_template("settings/index.html")


@profile.get("/")
def index():
    return render_template("profile.html")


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
    secret_key = os.environ.get("SECRET_KEY")
    if not secret_key:
        raise ValueError("No se ha definido la variable de entorno SECRET_KEY")

    database_url = os.environ.get("DATABASE_URL")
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
        SESSION_COOKIE_SECURE=(env == "production"),
    )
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
        # Rutas de la API: públicas por ahora. La autenticación con
        # token Bearer se agrega en 11.2 y 11.4.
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

        # Ya autenticado y entra al login: mandarlo al inicio
        if g.current_user is not None:
            if endpoint == "loginController.login":
                return redirect(url_for("home"))
            return None

        # Sin sesión válida: solo rutas públicas
        if endpoint in PUBLIC_ENDPOINTS:
            return None

        abort(401)

    @app.route('/')
    def home():
        return render_template('home.html')


    # Dejo las rutas comentadas por ahora =)

    # @app.route('/500')  # Enlace para probar el error 500
    # def forzar_500():
    #    abort(500)

    # @app.route('/401')  # Enlace para probar el error 401
    # def forzar_401():
    #    abort(401)


    app.register_blueprint(login_bp)
    app.register_blueprint(block_bp)
    app.register_blueprint(users)
    app.register_blueprint(sectors)
    app.register_blueprint(staff)
    app.register_blueprint(menu_types)
    app.register_blueprint(settings)
    app.register_blueprint(profile)
    csrf.exempt(api_bp)
    app.register_blueprint(api_bp)

    # Registrar manejadores de errores
    register_error_handlers(app)

    return app
