"""Fábrica de la aplicación Flask."""
from importlib import import_module

from flask import Flask
from flask_migrate import Migrate

from app.extensions import db
from flask_session import Session

migrate = Migrate()
server_session = Session()


def create_app():
    """Crea y configura la aplicación."""
    app = Flask(__name__, template_folder="../src/web/templates")
    app.config.from_object("app.config.Config")

    db.init_app(app)
    migrate.init_app(app, db)
    server_session.init_app(app)

    # Importar los modelos para que Alembic vea el esquema completo.
    import_module("app.database.models")

    from app.controllers.home import bp as home_bp
    from app.controllers.staff import bp as staff_bp
    
    app.register_blueprint(home_bp)
    app.register_blueprint(staff_bp)

    # ESTO ES PARA QUE SE PUEDA PROBAR SIN INICIAR SESION. BORRAR DESPUES
    if app.debug:
        from flask import redirect, session

        @app.get("/dev-login")
        def dev_login():
            session["user_id"] = 1  # id del admin creado por el seed
            return redirect("/admin/personal/nuevo")
    # ESTO ES PARA QUE SE PUEDA PROBAR SIN INICIAR SESION. BORRAR DESPUES

    return app