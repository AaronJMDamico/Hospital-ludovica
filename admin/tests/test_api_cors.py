"""CORS de la API: solo para /api y para los orígenes configurados."""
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


@pytest.fixture
def cors_env_sucio(monkeypatch):
    """Orígenes con espacios, barra final y entradas vacías."""
    monkeypatch.setenv("API_CORS_ORIGINS", f" {ORIGEN}/ , ,{OTRO_ORIGEN}")


@pytest.fixture
def cors_env_vacio(monkeypatch):
    """Variable definida pero vacía: CORS deshabilitado."""
    monkeypatch.setenv("API_CORS_ORIGINS", "")


@pytest.mark.parametrize("origen", [ORIGEN, ORIGEN_AJENO])
def test_respuestas_api_incluyen_vary_origin(cors_env, client, origen):
    """Toda respuesta de /api avisa a las cachés que varía según el Origin."""
    resp = client.get("/api/health", headers={"Origin": origen})
    assert "Origin" in resp.headers.get("Vary", "")


def test_no_se_envian_credenciales(cors_env, client):
    """La API usa Bearer: no se habilita Allow-Credentials."""
    resp = client.get("/api/health", headers={"Origin": ORIGEN})
    assert "Access-Control-Allow-Credentials" not in resp.headers


def test_sin_origin_no_hay_headers_cors(cors_env, client):
    """Un request sin Origin (no es un navegador cross-origin) no recibe CORS."""
    resp = client.get("/api/health")
    assert "Access-Control-Allow-Origin" not in resp.headers


@pytest.mark.parametrize(
    "origen",
    [
        "http://localhost:5174",
        "https://localhost:5173",
        "http://localhost",
        "http://localhost:5173.sitio-ajeno.example.com",
        "http://sub.localhost:5173",
        "null",
    ],
)
def test_origenes_casi_iguales_no_se_permiten(cors_env, client, origen):
    """La coincidencia es exacta: puerto, esquema o sufijos distintos se rechazan."""
    resp = client.get("/api/health", headers={"Origin": origen})
    assert "Access-Control-Allow-Origin" not in resp.headers


def test_preflight_a_ruta_protegida_no_exige_token(cors_env, client):
    """El preflight no lleva Authorization y no puede recibir 401."""
    resp = _preflight(client, ORIGEN, ruta="/api/sectors", metodo="GET")
    assert resp.status_code in (200, 204)
    assert resp.headers["Access-Control-Allow-Origin"] == ORIGEN


def test_preflight_autoriza_los_metodos_de_la_api(cors_env, client):
    """El preflight lista los métodos que usa la API y define un Max-Age."""
    resp = _preflight(client, ORIGEN)
    metodos = resp.headers["Access-Control-Allow-Methods"].upper()
    for metodo in ("GET", "POST", "PUT", "DELETE"):
        assert metodo in metodos
    assert resp.headers["Access-Control-Max-Age"].isdigit()


def test_peticion_autenticada_desde_origen_permitido(cors_env, client, api_auth):
    """Una llamada real con Bearer desde el front lleva el header CORS."""
    headers = {**api_auth("Sector Comedor"), "Origin": ORIGEN}
    resp = client.get("/api/auth/me", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["Access-Control-Allow-Origin"] == ORIGEN


def test_ruta_inexistente_de_api_incluye_cors(cors_env, client):
    """El 404 de una ruta /api inexistente también es legible por el front."""
    resp = client.get("/api/no-existe", headers={"Origin": ORIGEN})
    assert resp.status_code == 404
    assert resp.headers["Access-Control-Allow-Origin"] == ORIGEN


def test_405_incluye_cors(cors_env, client):
    """Un método no permitido también lleva CORS."""
    resp = client.get("/api/auth/login", headers={"Origin": ORIGEN})
    assert resp.status_code == 405
    assert resp.headers["Access-Control-Allow-Origin"] == ORIGEN


def test_origenes_con_espacios_y_barra_final(cors_env_sucio, client):
    """La lista tolera espacios, entradas vacías y una barra final."""
    for origen in (ORIGEN, OTRO_ORIGEN):
        resp = client.get("/api/health", headers={"Origin": origen})
        assert resp.headers["Access-Control-Allow-Origin"] == origen


def test_variable_vacia_deshabilita_cors(cors_env_vacio, client):
    """Con API_CORS_ORIGINS vacía, ningún origen queda permitido."""
    resp = client.get("/api/health", headers={"Origin": ORIGEN})
    assert resp.status_code == 200
    assert "Access-Control-Allow-Origin" not in resp.headers


@pytest.mark.parametrize("valor", ["*", f"{ORIGEN},*", " * "])
def test_comodin_hace_fallar_el_arranque(monkeypatch, tmp_path, valor):
    """Un comodín en la configuración se rechaza al crear la app."""
    from src.web import create_app

    monkeypatch.setenv("SECRET_KEY", "clave-solo-para-tests")
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    monkeypatch.setenv("API_CORS_ORIGINS", valor)
    monkeypatch.chdir(tmp_path)  # evita crear carpetas de sesión en el repo
    with pytest.raises(ValueError, match="API_CORS_ORIGINS"):
        create_app(env="development")
