"""11.6 · CORS: habilitado solo para /api y solo para los orígenes configurados.

Los orígenes salen de la variable de entorno ``API_CORS_ORIGINS`` (lista
separada por comas), que se lee al crear la app. Por eso el fixture que la
define tiene que pedirse **antes** que ``client``.
"""
import pytest

from tests.api_helpers import api_auth  # noqa: F401

ORIGEN = "http://localhost:5173"
OTRO_ORIGEN = "http://127.0.0.1:5173"
ORIGEN_AJENO = "http://sitio-ajeno.example.com"


@pytest.fixture
def cors_env(monkeypatch):
    """Define los orígenes permitidos antes de crear la app."""
    monkeypatch.setenv("API_CORS_ORIGINS", ORIGEN)


@pytest.fixture
def cors_env_varios(monkeypatch):
    """Define dos orígenes permitidos separados por coma."""
    monkeypatch.setenv("API_CORS_ORIGINS", f"{ORIGEN},{OTRO_ORIGEN}")


def _preflight(client, origen, ruta="/api/auth/login", metodo="POST"):
    return client.options(
        ruta,
        headers={
            "Origin": origen,
            "Access-Control-Request-Method": metodo,
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )


def test_preflight_origen_permitido(cors_env, client):
    """El preflight desde el front permitido autoriza el método y el header Authorization."""
    resp = _preflight(client, ORIGEN)
    assert resp.status_code in (200, 204)
    assert resp.headers["Access-Control-Allow-Origin"] == ORIGEN
    assert "POST" in resp.headers["Access-Control-Allow-Methods"]
    permitidos = resp.headers["Access-Control-Allow-Headers"].lower()
    assert "authorization" in permitidos
    assert "content-type" in permitidos


def test_origen_permitido_nunca_es_comodin(cors_env, client):
    """No se responde ``*``: se devuelve el origen concreto."""
    resp = client.get("/api/health", headers={"Origin": ORIGEN})
    assert resp.headers["Access-Control-Allow-Origin"] != "*"


def test_respuesta_normal_incluye_cors(cors_env, client):
    """Las respuestas reales de la API también llevan el header CORS."""
    resp = client.get("/api/health", headers={"Origin": ORIGEN})
    assert resp.status_code == 200
    assert resp.headers["Access-Control-Allow-Origin"] == ORIGEN


def test_errores_tambien_incluyen_cors(cors_env, client):
    """Un 401 lleva CORS: si no, el front no puede leer el error."""
    resp = client.get("/api/auth/me", headers={"Origin": ORIGEN})
    assert resp.status_code == 401
    assert resp.headers["Access-Control-Allow-Origin"] == ORIGEN


def test_origen_no_permitido_sin_cors(cors_env, client):
    """Un origen ajeno no recibe ``Access-Control-Allow-Origin``."""
    resp = client.get("/api/health", headers={"Origin": ORIGEN_AJENO})
    assert "Access-Control-Allow-Origin" not in resp.headers
    resp = _preflight(client, ORIGEN_AJENO)
    assert "Access-Control-Allow-Origin" not in resp.headers


def test_cors_no_aplica_fuera_de_api(cors_env, client):
    """La app privada no se abre a otros orígenes."""
    resp = client.get("/auth/login", headers={"Origin": ORIGEN})
    assert "Access-Control-Allow-Origin" not in resp.headers


def test_varios_origenes_permitidos(cors_env_varios, client):
    """Con una lista separada por comas, ambos orígenes quedan permitidos."""
    for origen in (ORIGEN, OTRO_ORIGEN):
        resp = client.get("/api/health", headers={"Origin": origen})
        assert resp.headers["Access-Control-Allow-Origin"] == origen
    resp = client.get("/api/health", headers={"Origin": ORIGEN_AJENO})
    assert "Access-Control-Allow-Origin" not in resp.headers


def test_origen_por_defecto_es_el_servidor_de_vite(monkeypatch, client_sin_env):
    """Sin la variable definida, se permite el dev server de Vite (localhost:5173)."""
    resp = client_sin_env.get("/api/health", headers={"Origin": ORIGEN})
    assert resp.headers.get("Access-Control-Allow-Origin") == ORIGEN


@pytest.fixture
def client_sin_env(monkeypatch, flask_app_sin_env):
    """Cliente de una app creada sin ``API_CORS_ORIGINS``."""
    return flask_app_sin_env.test_client()


@pytest.fixture
def flask_app_sin_env(monkeypatch):
    """App creada con la variable ``API_CORS_ORIGINS`` eliminada del entorno."""
    from app.extensions import db
    from app.database.seeds import run_seeds
    from src.web import create_app

    monkeypatch.delenv("API_CORS_ORIGINS", raising=False)
    monkeypatch.setenv("SECRET_KEY", "clave-solo-para-tests")
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    app = create_app(env="development")
    with app.app_context():
        db.create_all()
        run_seeds()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()