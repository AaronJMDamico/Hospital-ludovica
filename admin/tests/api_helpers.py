"""Funciones y fixtures compartidos por los tests de la API."""
from datetime import datetime, timedelta, timezone

import pytest

from app.database.models import Role, User
from app.database.models.access_token import AccessToken
from app.database.models.sector import Sector
from app.extensions import db
from tests.constantes import PASSWORD

ROLES_API = ("Jefe de Servicio", "Servicio de Alimentacion", "Sector Comedor")


# --- Fechas ----------------------------------------------------------------

def ahora_utc():
    """Hora actual en UTC, sin zona horaria (como se guarda en la base)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def a_utc_naive(texto):
    """Convierte un ISO 8601 (con o sin zona) a UTC sin zona horaria."""
    valor = datetime.fromisoformat(texto)
    if valor.tzinfo is not None:
        valor = valor.astimezone(timezone.utc).replace(tzinfo=None)
    return valor


# --- HTTP ------------------------------------------------------------------

def login_api(client, email, password=PASSWORD):
    """Hace ``POST /api/auth/login`` con credenciales JSON."""
    return client.post("/api/auth/login", json={"email": email, "password": password})


def obtener_token(client, email, password=PASSWORD):
    """Inicia sesión en la API y devuelve el token en texto plano."""
    resp = login_api(client, email, password)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()["token"]


def bearer(token):
    """Arma el header ``Authorization`` para un token."""
    return {"Authorization": f"Bearer {token}"}


def assert_error(resp, codigo):
    """Verifica el formato común de error JSON y devuelve el cuerpo."""
    assert resp.status_code == codigo, resp.get_data(as_text=True)
    assert "application/json" in resp.content_type
    cuerpo = resp.get_json()
    assert set(cuerpo) == {"error"}
    assert cuerpo["error"]["codigo"] == codigo
    assert isinstance(cuerpo["error"]["mensaje"], str) and cuerpo["error"]["mensaje"]
    return cuerpo


# --- Base de datos ---------------------------------------------------------

def crear_sector(app, nombre="Sector de prueba", activo=True, descripcion="Sector de prueba"):
    """Crea un sector y devuelve su id."""
    with app.app_context():
        sector = Sector(nombre=nombre, descripcion=descripcion, activo=activo)
        db.session.add(sector)
        db.session.commit()
        return sector.id


def modificar_usuario(app, email, activo=None, rol=None):
    """Bloquea o activa a un usuario, o le cambia el rol, directamente en la base."""
    with app.app_context():
        usuario = User.find_by_email(email)
        if activo is not None:
            usuario.activo = activo
        if rol is not None:
            usuario.rol_id = Role.query.filter_by(nombre=rol).one().id
        db.session.commit()


def tokens_de(app, email):
    """Devuelve ``(token_hash, revocado)`` de los tokens de un usuario, del más viejo al más nuevo."""
    with app.app_context():
        usuario = User.find_by_email(email)
        filas = db.session.scalars(
            db.select(AccessToken)
            .where(AccessToken.usuario_id == usuario.id)
            .order_by(AccessToken.id)
        ).all()
        return [(fila.token_hash, fila.revocado) for fila in filas]


def contar_tokens(app):
    """Cantidad total de tokens guardados."""
    with app.app_context():
        return db.session.scalar(db.select(db.func.count(AccessToken.id)))


def expirar_tokens(app):
    """Deja vencidos todos los tokens guardados."""
    with app.app_context():
        for token in db.session.scalars(db.select(AccessToken)).all():
            token.fecha_expiracion = ahora_utc() - timedelta(hours=1)
        db.session.commit()


# --- App y fixtures --------------------------------------------------------

def crear_app_con_entorno(monkeypatch, tmp_path, **entorno):
    """Crea una app leyendo las variables de entorno indicadas (``None`` borra la variable)."""
    from src.web import create_app

    monkeypatch.setenv("SECRET_KEY", "clave-solo-para-tests")
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.chdir(tmp_path)  # evita crear carpetas de sesión en el repo
    for nombre, valor in entorno.items():
        if valor is None:
            monkeypatch.delenv(nombre, raising=False)
        else:
            monkeypatch.setenv(nombre, valor)
    return create_app(env="development")


@pytest.fixture
def api_auth(client, make_user):
    """Crea un usuario con el rol dado, inicia sesión en la API y devuelve el header.

    Uso: ``headers = api_auth("Sector Comedor")``. El email por defecto
    se deriva del rol: ``api-sector-comedor@test.com``.
    """

    def _auth(rol, email=None, sector_id=None):
        email = email or f"api-{rol.lower().replace(' ', '-')}@test.com"
        make_user(rol, email=email, sector_id=sector_id)
        return bearer(obtener_token(client, email))

    return _auth