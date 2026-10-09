"""Base de la API: blueprint, errores en JSON y regresión de la app privada."""
import pytest
from flask import abort

from app.utils.api_errors import api_error
from tests.api_helpers import assert_error


@pytest.fixture
def rutas_temporales(flask_app):
    """Registra rutas temporales de prueba (antes del primer request)."""

    def forzar(codigo):
        abort(codigo)

    def romper():
        raise RuntimeError("fallo interno simulado")

    flask_app.add_url_rule("/api/_t/forzar/<int:codigo>", endpoint="t_forzar", view_func=forzar)
    flask_app.add_url_rule("/api/_t/romper", endpoint="t_romper", view_func=romper)


def test_health_ok(client):
    """GET /api/health responde 200 en JSON sin sesión."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert "application/json" in resp.content_type
    assert resp.get_json() == {"estado": "ok"}


def test_ruta_inexistente_api_404_json(client):
    """Un 404 bajo /api sale en JSON, no en HTML."""
    resp = client.get("/api/ruta-inexistente")
    assert_error(resp, 404)
    assert "html" not in resp.get_data(as_text=True).lower()


def test_api_exacto_404_json(client):
    """``/api`` sin barra ni subruta también responde en JSON."""
    assert_error(client.get("/api"), 404)


def test_health_post_405_json(client):
    """POST a una ruta solo GET de la API responde 405 en JSON."""
    assert_error(client.post("/api/health"), 405)


@pytest.mark.parametrize("codigo", [400, 401, 403, 409, 415])
def test_aborts_api_en_json(rutas_temporales, client, codigo):
    """Los abort de la API usan el formato común con su código."""
    assert_error(client.get(f"/api/_t/forzar/{codigo}"), codigo)


def test_api_error_con_detalles_opcionales(flask_app):
    """El helper solo incluye ``detalles`` cuando se pasan."""
    with flask_app.test_request_context():
        resp, codigo = api_error(400, "Solicitud inválida")
        assert codigo == 400
        assert resp.get_json() == {
            "error": {"codigo": 400, "mensaje": "Solicitud inválida"}
        }
        resp, codigo = api_error(
            400, "Solicitud inválida", detalles={"campo": "requerido"}
        )
        assert codigo == 400
        assert resp.get_json() == {
            "error": {
                "codigo": 400,
                "mensaje": "Solicitud inválida",
                "detalles": {"campo": "requerido"},
            }
        }


def test_500_api_json_sin_traza(rutas_temporales, flask_app, client):
    """Una excepción no controlada responde 500 genérico en JSON."""
    flask_app.config["PROPAGATE_EXCEPTIONS"] = False
    resp = client.get("/api/_t/romper")
    cuerpo = assert_error(resp, 500)
    assert cuerpo["error"]["mensaje"] == "Error interno del servidor"
    texto = resp.get_data(as_text=True)
    assert "Traceback" not in texto
    assert "fallo interno simulado" not in texto


def test_errores_fuera_de_api_siguen_en_html(client):
    """Regresión: fuera de /api los errores siguen en HTML."""
    no_existe = client.get("/ruta-que-no-existe")
    assert no_existe.status_code == 404
    assert "text/html" in no_existe.content_type

    sin_sesion = client.get("/usuarios/")
    assert sin_sesion.status_code == 401
    assert "text/html" in sin_sesion.content_type


def test_nada_fuera_de_api_quedo_publico(client):
    """Solo /api quedó eximido del login; el resto sigue protegido."""
    assert client.get("/api/health").status_code == 200
    assert client.get("/").status_code == 401
    assert client.get("/usuarios/").status_code == 401

# Nota: la comprobación de que /api está eximido del CSRF global se hace en
# test_api_auth.py (POST /api/auth/login con CSRF activado), porque recién ahí
# existe una ruta POST dentro del blueprint.