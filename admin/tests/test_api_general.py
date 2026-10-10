"""Datos generales de la API: sectores, tipos de menú, tipos de personal y configuración."""
import pytest

from app.database.models.configuration import Configuration
from app.extensions import db
from tests.api_helpers import (  # noqa: F401
    ROLES_API,
    api_auth,
    assert_error,
    bearer,
    crear_sector,
    esta_activo,
    lista_de,
    nombre_de,
)

RUTAS = (
    "/api/sectors",
    "/api/sectors/1",
    "/api/menu-types",
    "/api/personnel-types",
    "/api/configuration",
)


# ---------------------------------------------------------------------------
# Autenticación: 401 antes que cualquier otra regla
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ruta", RUTAS)
def test_sin_token_401(client, ruta):
    """Sin token, todos los endpoints responden 401."""
    assert_error(client.get(ruta), 401)


@pytest.mark.parametrize("ruta", RUTAS)
def test_token_invalido_401(client, ruta):
    """Un token inventado responde 401."""
    assert_error(client.get(ruta, headers=bearer("token-inventado")), 401)


def test_401_gana_al_404(client):
    """Un sector inexistente sin token responde 401, no 404."""
    assert_error(client.get("/api/sectors/999999"), 401)


# ---------------------------------------------------------------------------
# GET /api/sectors
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol", ("Servicio de Alimentacion", "Sector Comedor"))
def test_sectores_listado_ok(client, api_auth, rol):
    """Servicio de Alimentación y Sector Comedor listan sectores."""
    resp = client.get("/api/sectors", headers=api_auth(rol))
    assert resp.status_code == 200
    assert "application/json" in resp.content_type
    sectores = lista_de(resp.get_json())
    assert sectores, "El seed debería haber cargado sectores"
    for sector in sectores:
        for campo in ("id", "nombre", "descripcion"):
            assert campo in sector
        assert "estado" in sector or "activo" in sector


def test_sectores_jefe_de_servicio_403(flask_app, client, api_auth):
    """El Jefe de Servicio no puede listar sectores."""
    sector_id = crear_sector(flask_app)
    headers = api_auth("Jefe de Servicio", sector_id=sector_id)
    assert_error(client.get("/api/sectors", headers=headers), 403)


def test_sectores_por_defecto_solo_activos(flask_app, client, api_auth):
    """Sin parámetros solo se listan sectores activos."""
    crear_sector(flask_app, "Sector Activo Test", activo=True)
    crear_sector(flask_app, "Sector Inactivo Test", activo=False)
    headers = api_auth("Servicio de Alimentacion")
    sectores = lista_de(client.get("/api/sectors", headers=headers).get_json())
    nombres = {s["nombre"] for s in sectores}
    assert "Sector Activo Test" in nombres
    assert "Sector Inactivo Test" not in nombres
    assert all(esta_activo(s) for s in sectores)


def test_sectores_estado_activo_explicito(flask_app, client, api_auth):
    """``estado=activo`` equivale al valor por defecto."""
    crear_sector(flask_app, "Sector Inactivo Test", activo=False)
    headers = api_auth("Servicio de Alimentacion")
    sectores = lista_de(client.get("/api/sectors?estado=activo", headers=headers).get_json())
    assert "Sector Inactivo Test" not in {s["nombre"] for s in sectores}


def test_sectores_estado_todos_incluye_inactivos(flask_app, client, api_auth):
    """``estado=todos`` incluye los inactivos (necesario para períodos históricos)."""
    crear_sector(flask_app, "Sector Activo Test", activo=True)
    crear_sector(flask_app, "Sector Inactivo Test", activo=False)
    headers = api_auth("Servicio de Alimentacion")
    sectores = lista_de(client.get("/api/sectors?estado=todos", headers=headers).get_json())
    por_nombre = {s["nombre"]: s for s in sectores}
    assert "Sector Activo Test" in por_nombre
    assert "Sector Inactivo Test" in por_nombre
    assert esta_activo(por_nombre["Sector Inactivo Test"]) is False


def test_sectores_estado_invalido_400(client, api_auth):
    """Un valor de ``estado`` fuera de activo/todos responde 400."""
    headers = api_auth("Servicio de Alimentacion")
    assert_error(client.get("/api/sectors?estado=cualquiera", headers=headers), 400)


# ---------------------------------------------------------------------------
# GET /api/sectors/{id}
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol", ("Servicio de Alimentacion", "Sector Comedor"))
def test_sector_detalle_ok(flask_app, client, api_auth, rol):
    """Se obtiene el detalle de un sector."""
    sector_id = crear_sector(flask_app, "Sector Detalle", descripcion="Descripción de prueba")
    resp = client.get(f"/api/sectors/{sector_id}", headers=api_auth(rol))
    assert resp.status_code == 200
    sector = resp.get_json()
    assert sector["id"] == sector_id
    assert sector["nombre"] == "Sector Detalle"
    assert sector["descripcion"] == "Descripción de prueba"
    assert esta_activo(sector) is True


def test_sector_inactivo_se_puede_consultar(flask_app, client, api_auth):
    """El detalle devuelve sectores inactivos (trazabilidad histórica)."""
    sector_id = crear_sector(flask_app, "Sector Inactivo Test", activo=False)
    resp = client.get(f"/api/sectors/{sector_id}", headers=api_auth("Sector Comedor"))
    assert resp.status_code == 200
    assert esta_activo(resp.get_json()) is False


def test_sector_inexistente_404(client, api_auth):
    """Un sector que no existe responde 404 en JSON."""
    assert_error(client.get("/api/sectors/999999", headers=api_auth("Sector Comedor")), 404)


def test_sector_detalle_jefe_403(flask_app, client, api_auth):
    """El Jefe de Servicio no consulta el detalle de sectores (usa /auth/me)."""
    sector_id = crear_sector(flask_app)
    headers = api_auth("Jefe de Servicio", sector_id=sector_id)
    assert_error(client.get(f"/api/sectors/{sector_id}", headers=headers), 403)


# ---------------------------------------------------------------------------
# GET /api/menu-types y /api/personnel-types
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol", ROLES_API)
def test_tipos_de_menu_ok(flask_app, client, api_auth, rol):
    """Los tres roles operativos pueden consultar los tipos de menú."""
    sector_id = crear_sector(flask_app) if rol == "Jefe de Servicio" else None
    resp = client.get("/api/menu-types", headers=api_auth(rol, sector_id=sector_id))
    assert resp.status_code == 200
    tipos = lista_de(resp.get_json())
    nombres = {t["nombre"] for t in tipos}
    assert {"General", "Vegetariano", "Celiaco"} <= nombres
    assert all("id" in t for t in tipos)


@pytest.mark.parametrize("rol", ROLES_API)
def test_tipos_de_personal_ok(flask_app, client, api_auth, rol):
    """Los tres roles operativos pueden consultar los tipos de personal."""
    sector_id = crear_sector(flask_app) if rol == "Jefe de Servicio" else None
    resp = client.get("/api/personnel-types", headers=api_auth(rol, sector_id=sector_id))
    assert resp.status_code == 200
    tipos = lista_de(resp.get_json())
    nombres = {t["nombre"] for t in tipos}
    assert {"Residente", "Personal Fijo"} <= nombres
    assert all("id" in t for t in tipos)


@pytest.mark.parametrize("ruta", ("/api/menu-types", "/api/personnel-types", "/api/configuration"))
def test_catalogos_solo_lectura_405(client, api_auth, ruta):
    """Los catálogos son de solo lectura: POST responde 405."""
    assert_error(client.post(ruta, headers=api_auth("Sector Comedor"), json={}), 405)


# ---------------------------------------------------------------------------
# GET /api/configuration
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol", ROLES_API)
def test_configuracion_cualquier_autenticado(flask_app, client, api_auth, rol):
    """Cualquier usuario autenticado de las interfaces operativas puede leerla."""
    sector_id = crear_sector(flask_app) if rol == "Jefe de Servicio" else None
    resp = client.get("/api/configuration", headers=api_auth(rol, sector_id=sector_id))
    assert resp.status_code == 200
    cuerpo = resp.get_json()
    for campo in ("items_por_pagina", "sitio_en_mantenimiento", "mensaje_mantenimiento"):
        assert campo in cuerpo


def test_configuracion_refleja_la_base(flask_app, client, api_auth):
    """Los valores salen de la tabla de ajustes."""
    with flask_app.app_context():
        config = Configuration.obtener()
        config.items_por_pagina = 10
        config.mensaje_mantenimiento = "Volvemos pronto"
        db.session.commit()
    cuerpo = client.get("/api/configuration", headers=api_auth("Sector Comedor")).get_json()
    assert cuerpo["items_por_pagina"] == 10
    assert cuerpo["mensaje_mantenimiento"] == "Volvemos pronto"
    assert cuerpo["sitio_en_mantenimiento"] is False


def test_configuracion_sin_fila_500(flask_app, client, api_auth):
    """Si el seed no cargó la configuración, responde 500 en JSON (no revienta)."""
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        Configuration.query.delete()
        db.session.commit()
    flask_app.config["PROPAGATE_EXCEPTIONS"] = False
    resp = client.get("/api/configuration", headers=headers)
    cuerpo = assert_error(resp, 500)
    assert "Traceback" not in resp.get_data(as_text=True)
    assert cuerpo["error"]["mensaje"]


@pytest.mark.parametrize("valor", ["", "inactivo", "1"])
def test_sectores_estado_fuera_de_activo_o_todos_400(client, api_auth, valor):
    """Solo se aceptan ``activo`` y ``todos`` (el vacío también es inválido)."""
    headers = api_auth("Servicio de Alimentacion")
    assert_error(client.get(f"/api/sectors?estado={valor}", headers=headers), 400)


def test_jefe_recibe_403_antes_que_400(flask_app, client, api_auth):
    """El permiso se evalúa antes que la validación de los parámetros."""
    sector_id = crear_sector(flask_app)
    headers = api_auth("Jefe de Servicio", sector_id=sector_id)
    assert_error(client.get("/api/sectors?estado=cualquiera", headers=headers), 403)


@pytest.mark.parametrize(
    "ruta", ("/api/sectors", "/api/menu-types", "/api/personnel-types")
)
def test_listados_informan_el_total(client, api_auth, ruta):
    """Los listados devuelven ``items`` y un ``total`` coherente."""
    cuerpo = client.get(ruta, headers=api_auth("Servicio de Alimentacion")).get_json()
    assert isinstance(cuerpo, dict)
    assert isinstance(cuerpo["items"], list)
    assert cuerpo["total"] == len(cuerpo["items"])


def test_sector_con_id_no_numerico_404(client, api_auth):
    """Un id que no es entero responde 404 en JSON."""
    resp = client.get("/api/sectors/abc", headers=api_auth("Sector Comedor"))
    assert_error(resp, 404)


def test_sector_no_expone_usuarios(flask_app, client, api_auth):
    """El detalle del sector no incluye a sus Jefes de Servicio."""
    sector_id = crear_sector(flask_app, "Sector Privado")
    api_auth("Jefe de Servicio", email="jefe-sector@test.com", sector_id=sector_id)
    resp = client.get(f"/api/sectors/{sector_id}", headers=api_auth("Sector Comedor"))
    assert resp.status_code == 200
    assert "jefe-sector@test.com" not in resp.get_data(as_text=True)


def test_tipos_de_menu_son_exactamente_los_tres(client, api_auth):
    """El catálogo de menús es fijo: General, Vegetariano y Celiaco."""
    resp = client.get("/api/menu-types", headers=api_auth("Sector Comedor"))
    tipos = lista_de(resp.get_json())
    assert {t["nombre"] for t in tipos} == {"General", "Vegetariano", "Celiaco"}
    assert len(tipos) == 3


def test_tipos_de_personal_indican_si_requieren_sector(client, api_auth):
    """Los Residentes no requieren sector y el Personal Fijo sí."""
    resp = client.get("/api/personnel-types", headers=api_auth("Sector Comedor"))
    por_nombre = {t["nombre"]: t for t in lista_de(resp.get_json())}
    assert por_nombre["Residente"]["requiere_sector"] is False
    assert por_nombre["Personal Fijo"]["requiere_sector"] is True


def test_configuracion_tipos_de_datos(client, api_auth):
    """La configuración devuelve cada valor con su tipo real."""
    cuerpo = client.get(
        "/api/configuration", headers=api_auth("Sector Comedor")
    ).get_json()
    assert isinstance(cuerpo["items_por_pagina"], int)
    assert cuerpo["items_por_pagina"] > 0
    assert isinstance(cuerpo["sitio_en_mantenimiento"], bool)
    assert isinstance(cuerpo["mensaje_mantenimiento"], str)


def test_configuracion_refleja_el_modo_mantenimiento(flask_app, client, api_auth):
    """Con el sitio en mantenimiento, la API informa el flag."""
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        config = Configuration.obtener()
        config.sitio_en_mantenimiento = True
        db.session.commit()
    resp = client.get("/api/configuration", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["sitio_en_mantenimiento"] is True