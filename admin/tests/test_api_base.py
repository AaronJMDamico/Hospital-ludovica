"""Base de la API: blueprint /api, errores JSON y regresión privada."""
import pytest
from flask import abort

from app.utils.api_errors import api_error


def _registrar_forzar(flask_app):
    """Registra una ruta temporal que aborta con el código pedido."""

    def forzar(codigo):
        abort(codigo)

    flask_app.add_url_rule(
        "/api/forzar/<int:codigo>", endpoint="forzar", view_func=forzar
    )


def _es_error_json(resp, codigo):
    """Verifica el formato común de error JSON."""
    assert "application/json" in resp.content_type
    cuerpo = resp.get_json()
    assert set(cuerpo) == {"error"}
    assert cuerpo["error"]["codigo"] == codigo
    assert isinstance(cuerpo["error"]["mensaje"], str)
    assert cuerpo["error"]["mensaje"]
    assert "html" not in resp.get_data(as_text=True).lower()
    return cuerpo


def test_health_ok(client):
    """GET /api/health responde 200 en JSON sin sesión."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert "application/json" in resp.content_type
    assert resp.get_json() == {"estado": "ok"}


def test_ruta_inexistente_api_404_json(client):
    """Un 404 bajo /api sale en JSON, no en HTML."""
    resp = client.get("/api/ruta-inexistente")
    assert resp.status_code == 404
    _es_error_json(resp, 404)


def test_health_post_405_json(client):
    """POST a una ruta solo GET de la API responde 405 en JSON."""
    resp = client.post("/api/health")
    assert resp.status_code == 405
    _es_error_json(resp, 405)


@pytest.mark.parametrize("codigo", [400, 401, 403, 409, 415])
def test_aborts_api_en_json(flask_app, client, codigo):
    """Los abort de la API usan el formato común con su código."""
    _registrar_forzar(flask_app)
    resp = client.get(f"/api/forzar/{codigo}")
    assert resp.status_code == codigo
    _es_error_json(resp, codigo)


def test_api_error_con_detalles_opcionales(flask_app):
    """El helper solo incluye detalles cuando se pasan."""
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


def test_500_api_json_sin_traza(flask_app, client):
    """Una excepción no controlada responde 500 genérico en JSON."""
    def romper():
        raise RuntimeError("fallo interno simulado")

    flask_app.add_url_rule("/api/romper", endpoint="romper", view_func=romper)
    flask_app.config["PROPAGATE_EXCEPTIONS"] = False
    resp = client.get("/api/romper")
    assert resp.status_code == 500
    cuerpo = _es_error_json(resp, 500)
    assert cuerpo["error"]["mensaje"] == "Error interno del servidor"
    texto = resp.get_data(as_text=True)
    assert "Traceback" not in texto
    assert "fallo interno simulado" not in texto


def test_post_api_sin_csrf(client):
    """Un POST JSON a /api no es rechazado por CSRF.

    /api/health solo acepta GET y está en el blueprint eximido:
    sin el csrf.exempt respondería 400 en vez de 405.
    """
    resp = client.post("/api/health", json={"hola": "mundo"})
    assert resp.status_code == 405
    _es_error_json(resp, 405)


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
