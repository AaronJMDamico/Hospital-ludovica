import math
import os
from datetime import timedelta

from flask import Flask, Blueprint, abort, flash, request, redirect, render_template, session, url_for, g, flash
from sqlalchemy.orm import joinedload, selectinload

from app.utils.decorators import permission_required
from app.database.models.sector import Sector
from app.database.models import Role, User
from app.services.sector_admin import (
    SectorError,
    actualizar_sector,
    crear_sector,
    eliminar_sector,
)
from app.controllers.auth.login import login_bp # Blueprint de login
from app.extensions import db, migrate, csrf, session as server_session

from app.controllers.deliveries_page import bp as deliveries_page_bp
from app.controllers.api import api_bp # Blueprint de la API
from app.controllers.auth.login import login_bp # Blueprint de login
from app.controllers.user import user_bp # Blueprint de usuarios
from app.controllers.staff import staff_bp # Blueprint de personal
from app.controllers.staff_types import staff_types_bp
from app.controllers.menu_types import menu_types_bp
from app.controllers.requests import requests_bp
from app.controllers.quotas import quotas_bp

from app.database.models import User
from app.database.models.sector import Sector
from app.database.models import Configuration

from app.services.settings import (
    AjustesError,
    AjustesPermisoError,
    actualizar_ajustes,
    obtener_ajustes,
)

from app.utils.api.cors import init_cors
from app.utils.api.errors import es_ruta_api
from app.utils.paginations import paginate
from app.utils.decorators import permission_required

from app.forms.settings import SettingsForm
from src.web.handler import errores
from src.web.handler.errores import register_error_handlers # Función para registrar manejadores de errores


# Endpoints accesibles sin sesión. Lo que no figure acá queda protegido.
PUBLIC_ENDPOINTS = {"loginController.login",
                    "loginController.logout", "static"}

sectors = Blueprint("sectors", __name__, url_prefix="/sectores")
settings = Blueprint("settings", __name__, url_prefix="/configuracion")
profile = Blueprint("profile", __name__, url_prefix="/perfil")


def _require_sector_admin():
    if g.current_user.rol.nombre != "Administrador":
        abort(403)


def _jefes_disponibles(sector_id=None):
    stmt = (
        db.select(User)
        .join(Role, User.rol_id == Role.id)
        .where(
            Role.nombre == "Jefe de Servicio",
            db.or_(User.sector_id.is_(None), User.sector_id == sector_id)
            if sector_id is not None
            else User.sector_id.is_(None),
        )
        .order_by(User.apellido, User.nombre, User.id)
    )
    return db.session.scalars(stmt).all()


def _render_sector_form(sector, form_data, error=None, status=200):
    if hasattr(form_data, "getlist"):
        jefes_seleccionados = form_data.getlist("jefes")
    else:
        jefes_seleccionados = form_data.get("jefes", [])
    return (
        render_template(
            "sectors/form.html",
            sector=sector,
            form_data=form_data,
            jefes_seleccionados=jefes_seleccionados,
            error=error,
            jefes_disponibles=_jefes_disponibles(
                sector.id if sector is not None else None
            ),
        ),
        status,
    )


def _procesar_formulario_sector(sector):
    nombre = request.form.get("nombre", "")
    descripcion = request.form.get("descripcion", "")
    activo_raw = request.form.get("activo", "")
    jefe_ids_raw = request.form.getlist("jefes")

    if activo_raw not in ("true", "false"):
        return _render_sector_form(
            sector,
            request.form,
            "Selecciona si el sector estará activo o inactivo.",
            400,
        )
    if any(not valor.isdecimal() for valor in jefe_ids_raw):
        return _render_sector_form(
            sector,
            request.form,
            "La selección de Jefes de Servicio no es válida.",
            400,
        )

    try:
        jefe_ids = [int(valor) for valor in jefe_ids_raw]
        activo = activo_raw == "true"
        if sector is None:
            crear_sector(nombre, descripcion, activo, jefe_ids)
            mensaje = "El sector se creó correctamente."
        else:
            actualizar_sector(sector, nombre, descripcion, activo, jefe_ids)
            mensaje = "El sector se actualizó correctamente."
    except SectorError as exc:
        return _render_sector_form(sector, request.form, str(exc), 400)

    flash(mensaje, "success")
    return redirect(url_for("sectors.index"))


@sectors.get("/")
@permission_required("sector_index")
def index():
    _require_sector_admin()

    nombre = request.args.get("nombre", "").strip()
    estado = request.args.get("estado", "")
    jefe = request.args.get("jefe", "")
    ordenar = request.args.get("ordenar", "nombre")
    sentido = request.args.get("sentido", "asc")

    if estado not in ("", "activo", "inactivo"):
        abort(400, description="El filtro de estado no es válido.")
    if ordenar not in ("nombre", "fecha_creacion"):
        abort(400, description="El criterio de orden no es válido.")
    if sentido not in ("asc", "desc"):
        abort(400, description="El sentido del orden no es válido.")
    if jefe and not jefe.isdecimal():
        abort(400, description="El filtro de Jefe de Servicio no es válido.")

    stmt = db.select(Sector)
    if nombre:
        stmt = stmt.where(Sector.nombre.ilike(f"%{nombre}%"))
    if estado:
        stmt = stmt.where(Sector.activo.is_(estado == "activo"))
    if jefe:
        stmt = stmt.where(
            Sector.usuarios.any(
                db.and_(
                    User.id == int(jefe),
                    User.rol.has(Role.nombre == "Jefe de Servicio"),
                )
            )
        )

    columna_orden = (
        Sector.fecha_creacion if ordenar == "fecha_creacion" else Sector.nombre
    )
    criterio = columna_orden.asc() if sentido == "asc" else columna_orden.desc()
    desempate = Sector.id.asc() if sentido == "asc" else Sector.id.desc()
    stmt = stmt.options(
        selectinload(Sector.usuarios).joinedload(User.rol)
    ).order_by(criterio, desempate)
    pagina = paginate(stmt)
    jefes = db.session.scalars(
        db.select(User)
        .join(Role, User.rol_id == Role.id)
        .where(Role.nombre == "Jefe de Servicio", User.sector_id.is_not(None))
        .order_by(User.apellido, User.nombre, User.id)
    ).all()

    return render_template(
        "sectors/index.html",
        sectores=pagina.items,
        pagina=pagina,
        nombre_filtro=nombre,
        estado_filtro=estado,
        jefe_filtro=jefe,
        ordenar=ordenar,
        sentido=sentido,
        jefes=jefes,
    )


@sectors.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    _require_sector_admin()
    if request.method == "POST":
        return _procesar_formulario_sector(None)
    return _render_sector_form(
        None,
        {"nombre": "", "descripcion": "", "activo": "true", "jefes": []},
    )


@sectors.route("/<int:sector_id>/editar", methods=["GET", "POST"])
@permission_required("sector_update")
def editar(sector_id):
    _require_sector_admin()
    sector = db.session.get(Sector, sector_id)
    if sector is None:
        abort(404)
    if request.method == "POST":
        return _procesar_formulario_sector(sector)
    return _render_sector_form(
        sector,
        {
            "nombre": sector.nombre,
            "descripcion": sector.descripcion or "",
            "activo": "true" if sector.activo else "false",
            "jefes": [
                str(usuario.id)
                for usuario in sector.usuarios
                if usuario.rol.nombre == "Jefe de Servicio"
            ],
        },
    )


@sectors.get("/<int:sector_id>")
@permission_required("sector_show")
def mostrar(sector_id):
    _require_sector_admin()
    sector = db.session.scalar(
        db.select(Sector)
        .options(selectinload(Sector.usuarios).joinedload(User.rol))
        .where(Sector.id == sector_id)
    )
    if sector is None:
        abort(404)
    tiene_asociados = bool(
        sector.usuarios or sector.personal or sector.pedidos or sector.cupos
    )
    return render_template(
        "sectors/show.html",
        sector=sector,
        tiene_asociados=tiene_asociados,
    )


@sectors.post("/<int:sector_id>/eliminar")
@permission_required("sector_destroy")
def eliminar(sector_id):
    _require_sector_admin()
    sector = db.session.get(Sector, sector_id)
    if sector is None:
        abort(404)
    try:
        nombre = sector.nombre
        eliminar_sector(sector)
    except SectorError as exc:
        flash(str(exc), "error")
        return redirect(url_for("sectors.mostrar", sector_id=sector_id))

    flash(f"El sector {nombre} se eliminó correctamente.", "success")
    return redirect(url_for("sectors.index"))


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
                return redirect(url_for("home"))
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

    @app.route('/')
    def home():
        return render_template('home.html')

    app.register_blueprint(login_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(sectors)
    app.register_blueprint(menu_types_bp)
    app.register_blueprint(staff_types_bp)
    app.register_blueprint(settings)
    app.register_blueprint(profile)
    csrf.exempt(api_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(deliveries_page_bp)
    app.register_blueprint(requests_bp)
    app.register_blueprint(quotas_bp)

    # Registrar manejadores de errores
    register_error_handlers(app)

    return app
