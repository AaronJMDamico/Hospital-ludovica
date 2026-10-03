"""Fixtures compartidos: app con SQLite en memoria, seeds, usuarios y login."""
import pytest

from tests.constantes import PASSWORD
from app.database.models import Role, User
from app.database.seeds import run_seeds
from app.extensions import db
from src.web import create_app

ADMIN_EMAIL = "admin@hospital-ludovica.gob.ar"
ADMIN_PASSWORD = "CambiarInmediatamente123"


@pytest.fixture
def flask_app(tmp_path, monkeypatch):
    """App aislada por test: BD en memoria, sesiones en carpeta temporal."""
    monkeypatch.setenv("SECRET_KEY", "clave-solo-para-tests")
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    app = create_app(
        env="development",
        test_config={
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SESSION_FILE_DIR": str(tmp_path / "sessions"),
        },
    )
    with app.app_context():
        db.create_all()
        run_seeds()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(flask_app):
    """Cliente HTTP de pruebas."""
    return flask_app.test_client()


@pytest.fixture
def make_user(flask_app):
    """Crea un usuario con el rol indicado y devuelve su id."""

    def _make(rol_nombre, email=None, activo=True, sector_id=None):
        with flask_app.app_context():
            rol = Role.query.filter_by(nombre=rol_nombre).one()
            n = User.query.count()
            user = User.create(
                email=email or f"user{n}@test.com",
                nombre="Test",
                apellido=rol_nombre,
                dni=f"1000{n:04d}",
                password=PASSWORD,
                rol_id=rol.id,
                sector_id=sector_id,
            )
            if not activo:
                user.activo = False
                db.session.commit()
            return user.id

    return _make


@pytest.fixture
def login(client):
    """Inicia sesión por HTTP y devuelve la respuesta."""

    def _login(email, password=PASSWORD):
        return client.post("/auth/login", data={"email": email, "password": password})

    return _login


@pytest.fixture
def email_de(flask_app):
    """Devuelve el email de un usuario a partir de su id."""

    def _email(user_id):
        with flask_app.app_context():
            return db.session.get(User, user_id).email

    return _email