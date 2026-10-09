"""Decoradores de la API: autenticación por token, permisos por rol y alcance por sector."""
import pytest
from flask import abort, g, jsonify

from app.database.models import Role, User
from app.extensions import db
from app.utils.api_decorators import (
    api_permission_required,
    sector_del_jefe,
    token_required,
)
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
    "/api/_t/solo-permiso",
    "/api/_t/con-regla",
    "/api/_t/alcance",
)

RUTAS_CON_PERMISO = ("/api/_t/con-permiso", "/api/_t/solo-permiso")


def _cambiar_rol(app, email, nombre_rol):
    """Cambia el rol de un usuario directamente en la base."""
    with app.app_context():
        rol = Role.query.filter_by(nombre=nombre_rol).one()
        User.find_by_email(email).rol_id = rol.id
        db.session.commit()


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

    @api_permission_required("sector_index")
    def solo_permiso():
        return jsonify({"ok": True})

    @token_required
    def con_regla():
        abort(409)

    @token_required
    def alcance():
        return jsonify({"sector_id": sector_del_jefe()})

    reglas = {
        "solo-token": solo_token,
        "con-permiso": con_permiso,
        "solo-permiso": solo_permiso,
        "con-regla": con_regla,
        "alcance": alcance,
    }
    for nombre, vista in reglas.items():
        flask_app.add_url_rule(
            f"/api/_t/{nombre}", endpoint=f"t_{nombre.replace('-', '_')}", view_func=vista
        )


# ---------------------------------------------------------------------------
# Autenticación
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ruta", RUTAS)
def test_sin_token_401(rutas_temporales, client, ruta):
    """Verifica que sin token una ruta protegida responde 401 en JSON."""
    assert_error(client.get(ruta), 401)


@pytest.mark.parametrize("ruta", RUTAS)
def test_token_basura_401(rutas_temporales, client, ruta):
    """Verifica que un token inventado responde 401."""
    assert_error(client.get(ruta, headers=bearer("token-inventado")), 401)


def test_token_valido_deja_pasar_y_expone_el_usuario(rutas_temporales, client, api_auth):
    """Verifica que con token válido se ejecuta la vista y se conoce al usuario autenticado."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    resp = client.get("/api/_t/solo-token", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json() == {"email": EMAIL}


def test_401_antes_que_la_regla_de_negocio(rutas_temporales, client, api_auth):
    """Verifica que sin token se responde 401 y con token se llega a la regla de negocio."""
    assert_error(client.get("/api/_t/con-regla"), 401)
    assert_error(client.get("/api/_t/con-regla", headers=api_auth("Sector Comedor")), 409)


def test_token_vencido_401(rutas_temporales, flask_app, client, api_auth):
    """Verifica que un token vencido es rechazado."""
    headers = api_auth("Sector Comedor")
    expirar_tokens(flask_app)
    assert_error(client.get("/api/_t/solo-token", headers=headers), 401)


def test_token_revocado_401(rutas_temporales, client, api_auth):
    """Verifica que un token revocado es rechazado."""
    headers = api_auth("Sector Comedor")
    client.post("/api/auth/logout", headers=headers)
    assert_error(client.get("/api/_t/solo-token", headers=headers), 401)


def test_usuario_bloqueado_401(rutas_temporales, flask_app, client, api_auth):
    """Verifica que el token de un usuario bloqueado es rechazado."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    cambiar_activo(flask_app, EMAIL, False)
    assert_error(client.get("/api/_t/solo-token", headers=headers), 401)


# ---------------------------------------------------------------------------
# Rol y permisos
# ---------------------------------------------------------------------------


def test_rol_no_permitido_despues_del_login_403(rutas_temporales, flask_app, client, api_auth):
    """Verifica que si el usuario pasa a un rol sin acceso a la API su token responde 403."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    assert client.get("/api/_t/solo-token", headers=headers).status_code == 200
    _cambiar_rol(flask_app, EMAIL, "Administrador")
    assert_error(client.get("/api/_t/solo-token", headers=headers), 403)
    assert_error(client.get("/api/auth/me", headers=headers), 403)


@pytest.mark.parametrize("ruta", RUTAS_CON_PERMISO)
def test_401_antes_que_el_403(rutas_temporales, client, ruta):
    """Verifica que sin token se responde 401 y no 403 en rutas que exigen permiso."""
    assert_error(client.get(ruta), 401)


@pytest.mark.parametrize("ruta", RUTAS_CON_PERMISO)
def test_403_si_el_rol_no_tiene_el_permiso(rutas_temporales, flask_app, client, api_auth, ruta):
    """Verifica que el Jefe de Servicio, sin el permiso sector_index, recibe 403."""
    sector_id = crear_sector(flask_app)
    headers = api_auth("Jefe de Servicio", sector_id=sector_id)
    assert_error(client.get(ruta, headers=headers), 403)


@pytest.mark.parametrize("ruta", RUTAS_CON_PERMISO)
@pytest.mark.parametrize("rol", ("Servicio de Alimentacion", "Sector Comedor"))
def test_200_si_el_rol_tiene_el_permiso(rutas_temporales, client, api_auth, rol, ruta):
    """Verifica que los roles con el permiso sector_index acceden."""
    resp = client.get(ruta, headers=api_auth(rol))
    assert resp.status_code == 200
    assert resp.get_json() == {"ok": True}


# ---------------------------------------------------------------------------
# Alcance por sector
# ---------------------------------------------------------------------------


def test_sector_del_jefe_sale_del_token_y_no_del_cliente(rutas_temporales, flask_app, client, api_auth):
    """Verifica que el sector del Jefe de Servicio sale del usuario autenticado, no de un parámetro."""
    sector_id = crear_sector(flask_app, "Sector Propio")
    otro_id = crear_sector(flask_app, "Sector Ajeno")
    headers = api_auth("Jefe de Servicio", sector_id=sector_id)
    resp = client.get(f"/api/_t/alcance?sector_id={otro_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json() == {"sector_id": sector_id}


@pytest.mark.parametrize("rol", ("Servicio de Alimentacion", "Sector Comedor"))
def test_sector_del_jefe_es_none_para_otros_roles(rutas_temporales, client, api_auth, rol):
    """Verifica que los roles que no son Jefe de Servicio no tienen alcance por sector."""
    resp = client.get("/api/_t/alcance", headers=api_auth(rol))
    assert resp.status_code == 200
    assert resp.get_json() == {"sector_id": None}


def test_jefe_sin_sector_403(rutas_temporales, client, api_auth):
    """Verifica que un Jefe de Servicio sin sector asignado recibe 403 y no acceso a todos los sectores."""
    headers = api_auth("Jefe de Servicio", sector_id=None)
    assert_error(client.get("/api/_t/alcance", headers=headers), 403)


# ---------------------------------------------------------------------------
# Comportamiento de los decoradores
# ---------------------------------------------------------------------------


def test_decoradores_conservan_el_nombre_de_la_vista(rutas_temporales, flask_app):
    """Verifica que los decoradores conservan el nombre de la vista decorada."""
    vistas = flask_app.view_functions
    assert vistas["t_solo_token"].__name__ == "solo_token"
    assert vistas["t_con_permiso"].__name__ == "con_permiso"
    assert vistas["t_solo_permiso"].__name__ == "solo_permiso"