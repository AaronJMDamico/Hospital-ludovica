import os
from datetime import timedelta

from flask import Flask, Blueprint, abort, flash, request, redirect, render_template, session, url_for, g
from sqlalchemy.orm import selectinload

from app.forms.settings import SettingsForm
from app.services.settings import (
    AjustesError,
    AjustesPermisoError,
    actualizar_ajustes,
    obtener_ajustes,
)
from app.utils.decorators import permission_required
from app.utils.paginations import paginate
from app.database.models.catalogues import MenuType
from app.database.models.sector import Sector
from app.database.models.staff import Staff
from app.database.models import Configuration, User
from app.controllers.auth.login import login_bp  # Blueprint de login
# Blueprint de bloqueo de usuarios
from app.controllers.user.block import block_bp
from app.extensions import db, migrate, csrf, session as server_session
from src.web.handler import errores
# Función para registrar manejadores de errores
from src.web.handler.errores import register_error_handlers

# Endpoints accesibles sin sesión. Lo que no figure acá queda protegido.
PUBLIC_ENDPOINTS = {"loginController.login",
                    "loginController.logout", "static"}

users = Blueprint("users", __name__, url_prefix="/usuarios")
sectors = Blueprint("sectors", __name__, url_prefix="/sectores")
staff = Blueprint("staff", __name__, url_prefix="/personal")
menu_types = Blueprint("menu_types", __name__, url_prefix="/tipos-menu")
settings = Blueprint("settings", __name__, url_prefix="/configuracion")
profile = Blueprint("profile", __name__, url_prefix="/perfil")


@users.get("/")
@permission_required("usuario_index")
def index():
    pagina = paginate(
        db.select(User)
        .options(selectinload(User.rol))
        .order_by(User.apellido, User.nombre, User.id)
    )
    return render_template("users/index.html", usuarios=pagina.items, pagina=pagina)


@sectors.get("/")
@permission_required("sector_index")
def index():
    pagina = paginate(db.select(Sector).order_by(Sector.nombre))
    return render_template("sectors/index.html", sectores=pagina.items, pagina=pagina)


@staff.get("/")
@permission_required("personal_index")
def index():
    pagina = paginate(
        db.select(Staff)
        .options(
            selectinload(Staff.tipo_personal),
            selectinload(Staff.tipo_menu),
            selectinload(Staff.sector),
        )
        .order_by(Staff.apellido, Staff.nombre, Staff.id)
    )
    return render_template("staff/index.html", personal=pagina.items, pagina=pagina)


@menu_types.get("/")
@permission_required("tipo_menu_index")
def index():
    pagina = paginate(db.select(MenuType).order_by(MenuType.nombre))
    return render_template("menu_types/index.html", tipos_menu=pagina.items, pagina=pagina)


@settings.route("/", methods=["GET", "POST"])
@permission_required("configuracion_show")
def index():
    puede_editar = g.current_user.has_permission("configuracion_update")
    form = SettingsForm(obj=obtener_ajustes())
    if form.validate_on_submit():
        try:
            actualizar_ajustes(
                g.current_user,
                items_por_pagina=form.items_por_pagina.data,
                sitio_en_mantenimiento=form.sitio_en_mantenimiento.data,
                mensaje_mantenimiento=form.mensaje_mantenimiento.data,
            )
        except AjustesPermisoError:
            abort(403)
        except AjustesError as e:
            flash(str(e), "error")
        else:
            flash("Ajustes actualizados correctamente.", "success")
            return redirect(url_for("settings.index"))
    return render_template("settings/index.html", form=form, puede_editar=puede_editar)


@profile.get("/")
def index():
    return render_template("profile.html")


def create_app(env="development", static_folder="../../static", test_config=None):
    app = Flask(__name__, static_folder=static_folder)
    secret_key = os.environ.get("SECRET_KEY")
    if not secret_key:
        raise ValueError("No se ha definido la variable de entorno SECRET_KEY")

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Falta definir DATABASE_URL en esta terminal.")

    app.config.update(
        SECRET_KEY=secret_key,
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_TYPE="filesystem",
        SESSION_PERMANENT=True,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=(env == "production"),
    )
    app.config.update(test_config or {})
    db.init_app(app)
    migrate.init_app(app, db)
    server_session.init_app(app)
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
                    "maintenance.html", mensaje=config.mensaje_mantenimiento
                ), 503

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

    # Registrar manejadores de errores
    register_error_handlers(app)

    return app
