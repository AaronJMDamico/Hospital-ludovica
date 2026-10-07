"""Helpers y fixtures compartidos por los tests de la API.

Los tests de la API importan desde acá lo que necesitan. Para usar el
fixture ``api_auth`` hay que importarlo explícitamente en el módulo::

    from tests.api_helpers import api_auth  # noqa: F401
"""
from datetime import datetime, timedelta, timezone

import pytest

from app.database.models.access_token import AccessToken
from app.database.models.sector import Sector
from app.database.models.user import User
from app.extensions import db
from tests.constantes import PASSWORD

ROLES_API = ("Jefe de Servicio", "Servicio de Alimentacion", "Sector Comedor")


# ---------------------------------------------------------------------------
# Fechas
# ---------------------------------------------------------------------------


def ahora_utc():
    """Hora actual en UTC, sin zona horaria (como se guarda en la base)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def a_utc_naive(texto):
    """Convierte un ISO 8601 (con o sin zona) a UTC sin zona horaria."""
    valor = datetime.fromisoformat(texto)
    if valor.tzinfo is not None:
        valor = valor.astimezone(timezone.utc).replace(tzinfo=None)
    return valor


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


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
    assert isinstance(cuerpo["error"]["mensaje"], str)
    assert cuerpo["error"]["mensaje"]
    return cuerpo


def nombre_de(valor):
    """Devuelve el nombre de un valor que puede ser texto u objeto con ``nombre``."""
    return valor["nombre"] if isinstance(valor, dict) else valor


def lista_de(cuerpo):
    """Extrae la lista de resultados, sea una lista o un objeto que la contiene."""
    if isinstance(cuerpo, list):
        return cuerpo
    for clave in ("items", "data", "results", "sectores", "tipos"):
        if isinstance(cuerpo.get(clave), list):
            return cuerpo[clave]
    for valor in cuerpo.values():
        if isinstance(valor, list):
            return valor
    raise AssertionError(f"No se encontró una lista en la respuesta: {cuerpo!r}")


def esta_activo(sector):
    """Indica si un sector serializado está activo (campo ``activo`` o ``estado``)."""
    if "activo" in sector:
        return bool(sector["activo"])
    estado = sector["estado"]
    return estado is True or str(estado).lower() == "activo"


# ---------------------------------------------------------------------------
# Base de datos
# ---------------------------------------------------------------------------


def crear_sector(app, nombre="Sector de prueba", activo=True, descripcion="Sector creado por un test"):
    """Crea un sector y devuelve su id."""
    with app.app_context():
        sector = Sector(nombre=nombre, descripcion=descripcion, activo=activo)
        db.session.add(sector)
        db.session.commit()
        return sector.id


def tokens_de(app, email):
    """Devuelve ``(token_hash, revocado, fecha_creacion, fecha_expiracion)`` de un usuario."""
    with app.app_context():
        usuario = User.find_by_email(email)
        filas = db.session.scalars(
            db.select(AccessToken)
            .where(AccessToken.usuario_id == usuario.id)
            .order_by(AccessToken.id)
        ).all()
        return [
            (f.token_hash, f.revocado, f.fecha_creacion, f.fecha_expiracion)
            for f in filas
        ]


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


def cambiar_activo(app, email, activo):
    """Activa o bloquea a un usuario directamente en la base."""
    with app.app_context():
        User.find_by_email(email).activo = activo
        db.session.commit()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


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
