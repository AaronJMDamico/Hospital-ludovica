import os

from flask import Flask, Blueprint, abort, redirect, render_template, session, url_for
from app.extensions import db
from app.database.models.sector import Sector

from web.handler import errores
from app.extensions import db, migrate
from app.config import Config


users = Blueprint("users", __name__, url_prefix="/usuarios")
sectors = Blueprint("sectors", __name__, url_prefix="/sectores")
staff = Blueprint("staff", __name__, url_prefix="/personal")
menu_types = Blueprint("menu_types", __name__, url_prefix="/tipos-menu")
settings = Blueprint("settings", __name__, url_prefix="/configuracion")
profile = Blueprint("profile", __name__, url_prefix="/perfil")
auth = Blueprint("auth", __name__)


def inject_user():
    nombre = session.get('nombre', '')
    apellido = session.get('apellido', '')
    return {
        'usuario': {
            'nombre': nombre,
            'apellido': apellido,
            'nombre_completo': f"{nombre} {apellido}".strip() or 'Usuario',
        }
    }


@users.get("/")
def index():
    return render_template("users/index.html")


@sectors.get("/")
def index():
    # Consulta los sectores en orden y los entrega a la plantilla.
    sectores = Sector.query.order_by(Sector.nombre).all()
    return render_template("sectors/index.html", sectores=sectores)


@staff.get("/")
def index():
    return render_template("staff/index.html")


@menu_types.get("/")
def index():
    return render_template("menu_types/index.html")


@settings.get("/")
def index():
    return render_template("settings/index.html")


@profile.get("/")
def index():
    return render_template("profile.html")


@auth.get("/cerrar-sesion")
def logout():
    session.clear()
    return redirect(url_for("home"))


def create_app(env="development", static_folder="../../static"):
    app = Flask(__name__, static_folder=static_folder)
    app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Falta definir DATABASE_URL en esta terminal.")

    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)

    @app.cli.command("init-db")
    def init_db_command():
        """Crea las tablas definidas por los modelos registrados."""
        import app.database.models

        db.create_all()
        print("Tablas creadas correctamente.")

    @app.cli.command("seed")
    def seed_command():
        """Carga los datos iniciales del sistema."""
        from app.database.seeds import run_seeds

        run_seeds()
    
    app.context_processor(inject_user)

    app.register_blueprint(users)
    app.register_blueprint(sectors)
    app.register_blueprint(staff)
    app.register_blueprint(menu_types)
    app.register_blueprint(settings)
    app.register_blueprint(profile)
    app.register_blueprint(auth)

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
