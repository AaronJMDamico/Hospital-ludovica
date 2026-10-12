import os
from datetime import timedelta

from flask import Flask, Blueprint, abort, request, redirect, render_template, session, url_for, g, flash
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
from app.controllers.user.block import block_bp # Blueprint de bloqueo de usuarios
from app.extensions import db, migrate, csrf, session as server_session
from src.web.handler import errores
from src.web.handler.errores import register_error_handlers # Función para registrar manejadores de errores

PUBLIC_ENDPOINTS = {"loginController.login", "loginController.logout", "static"} # Endpoints accesibles sin sesión. Lo que no figure acá queda protegido.

users = Blueprint("users", __name__, url_prefix="/usuarios")
sectors = Blueprint("sectors", __name__, url_prefix="/sectores")
staff = Blueprint("staff", __name__, url_prefix="/personal")
menu_types = Blueprint("menu_types", __name__, url_prefix="/tipos-menu")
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


@users.get("/")
@permission_required("usuario_index")
def index():
    return render_template("users/index.html")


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

    sectores = db.session.scalars(stmt).all()
    jefes = db.session.scalars(
        db.select(User)
        .join(Role, User.rol_id == Role.id)
        .where(Role.nombre == "Jefe de Servicio", User.sector_id.is_not(None))
        .order_by(User.apellido, User.nombre, User.id)
    ).all()

    return render_template(
        "sectors/index.html",
        sectores=sectores,
        nombre_filtro=nombre,
        estado_filtro=estado,
        jefe_filtro=jefe,
        ordenar=ordenar,
        sentido=sentido,
        jefes=jefes,
    )


@sectors.route("/nuevo", methods=["GET", "POST"])
@permission_required("sector_new")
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
