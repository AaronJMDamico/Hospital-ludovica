"""11.4 · Decoradores de la API: 401 antes que cualquier regla, 403 por permiso.

Registra rutas temporales con los decoradores y prueba su comportamiento.
Si los nombres o el módulo de los decoradores son otros, ajustar solo
la línea de import de ``app.utils.api_decorators``.
"""
import pytest
from flask import abort, g, jsonify

from app.utils.api_decorators import api_permission_required, token_required
from tests.api_helpers import (  # noqa: F401
    api_auth,
    assert_error,
    bearer,
    cambiar_activo,
    crear_sector,
    expirar_tokens,
)

EMAIL = "decorador@test.com"

RUTAS = (
    "/api/_t/solo-token",
    "/api/_t/con-permiso",
    "/api/_t/con-regla",
)


@pytest.fixture
def rutas_temporales(flask_app):
    """Registra rutas protegidas con los decoradores (antes del primer request)."""

    @token_required
    def solo_token():
        return jsonify({"email": g.current_user.email})

    @token_required
    @api_permission_required("sector_index")
    def con_permiso():
        return jsonify({"ok": True})

    @token_required
    def con_regla():
        abort(409)

    flask_app.add_url_rule("/api/_t/solo-token", endpoint="t_solo_token", view_func=solo_token)
    flask_app.add_url_rule("/api/_t/con-permiso", endpoint="t_con_permiso", view_func=con_permiso)
    flask_app.add_url_rule("/api/_t/con-regla", endpoint="t_con_regla", view_func=con_regla)


@pytest.mark.parametrize("ruta", RUTAS)
def test_sin_token_401(rutas_temporales, client, ruta):
    """Sin token, toda ruta protegida responde 401 en JSON."""
    assert_error(client.get(ruta), 401)


@pytest.mark.parametrize("ruta", RUTAS)
def test_token_basura_401(rutas_temporales, client, ruta):
    """Un token inventado responde 401."""
    assert_error(client.get(ruta, headers=bearer("token-inventado")), 401)


def test_token_valido_deja_pasar_y_expone_el_usuario(rutas_temporales, client, api_auth):
    """Con token válido la vista se ejecuta y ``g.current_user`` es el usuario del token."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    resp = client.get("/api/_t/solo-token", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json() == {"email": EMAIL}


def test_401_antes_que_la_regla_de_negocio(rutas_temporales, client, api_auth):
    """Sin token gana el 401; con token se llega a la regla de negocio (409)."""
    assert_error(client.get("/api/_t/con-regla"), 401)
    assert_error(client.get("/api/_t/con-regla", headers=api_auth("Sector Comedor")), 409)


def test_401_antes_que_el_403(rutas_temporales, client):
    """Una ruta que exige permiso responde 401 (no 403) si no hay token."""
    assert_error(client.get("/api/_t/con-permiso"), 401)


def test_403_si_el_rol_no_tiene_el_permiso(rutas_temporales, client, flask_app, api_auth):
    """El Jefe de Servicio no tiene ``sector_index``: 403."""
    sector_id = crear_sector(flask_app)
    headers = api_auth("Jefe de Servicio", sector_id=sector_id)
    assert_error(client.get("/api/_t/con-permiso", headers=headers), 403)


@pytest.mark.parametrize("rol", ("Servicio de Alimentacion", "Sector Comedor"))
def test_200_si_el_rol_tiene_el_permiso(rutas_temporales, client, api_auth, rol):
    """Los roles con ``sector_index`` acceden."""
    resp = client.get("/api/_t/con-permiso", headers=api_auth(rol))
    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True}


def test_token_vencido_401(rutas_temporales, flask_app, client, api_auth):
    """Un token vencido no pasa el decorador."""
    headers = api_auth("Sector Comedor")
    expirar_tokens(flask_app)
    assert_error(client.get("/api/_t/solo-token", headers=headers), 401)


def test_token_revocado_401(rutas_temporales, client, api_auth):
    """Un token revocado (logout) no pasa el decorador."""
    headers = api_auth("Sector Comedor")
    client.post("/api/auth/logout", headers=headers)
    assert_error(client.get("/api/_t/solo-token", headers=headers), 401)


def test_usuario_bloqueado_401(rutas_temporales, flask_app, client, api_auth):
    """Si el usuario fue bloqueado, el decorador rechaza su token."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    cambiar_activo(flask_app, EMAIL, False)
    assert_error(client.get("/api/_t/solo-token", headers=headers), 401)