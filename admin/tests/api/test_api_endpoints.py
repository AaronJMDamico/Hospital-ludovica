"""Endpoints de la API: errores en JSON, datos generales y CORS."""
import pytest
from flask import abort

from app.database.models.configuration import Configuration
from app.extensions import db
from app.utils.api.errors import api_error
from tests.api.api_helpers import (  # noqa: F401
    ROLES_API,
    api_auth,
    assert_error,
    bearer,
    crear_app_con_entorno,
    crear_sector,
)

ORIGEN = "http://localhost:5173"
OTRO_ORIGEN = "http://127.0.0.1:5173"
ORIGEN_AJENO = "http://sitio-ajeno.example.com"


@pytest.fixture
def rutas_temporales(flask_app):
    """Registra rutas de prueba que fallan a propósito (antes del primer request)."""

    def forzar(codigo):
        abort(codigo)

    def romper():
        raise RuntimeError("fallo interno simulado")

    flask_app.add_url_rule("/api/_t/forzar/<int:codigo>", endpoint="t_forzar", view_func=forzar)
    flask_app.add_url_rule("/api/_t/romper", endpoint="t_romper", view_func=romper)


# --- Base y errores --------------------------------------------------------

def test_health_es_publico(client):
    """Verifica que GET /api/health responde 200 en JSON sin sesión ni token."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert "application/json" in resp.content_type
    assert resp.get_json() == {"estado": "ok"}


@pytest.mark.parametrize(
    "metodo,ruta,codigo",
    [
        ("get", "/api/ruta-inexistente", 404),
        ("get", "/api", 404),
        ("post", "/api/health", 405),
        ("get", "/api/_t/forzar/400", 400),
        ("get", "/api/_t/forzar/401", 401),
        ("get", "/api/_t/forzar/403", 403),
        ("get", "/api/_t/forzar/409", 409),
        ("get", "/api/_t/forzar/415", 415),
    ],
)
def test_los_errores_de_la_api_salen_en_json(rutas_temporales, client, metodo, ruta, codigo):
    """Verifica que los errores bajo /api usan el formato común de error en JSON y no en HTML."""
    resp = getattr(client, metodo)(ruta)
    assert_error(resp, codigo)
    assert "html" not in resp.get_data(as_text=True).lower()


def test_api_error_incluye_detalles_solo_si_se_pasan(flask_app):
    """Verifica que api_error incluye detalles solo cuando se pasan."""
    with flask_app.test_request_context():
        resp, codigo = api_error(400, "Solicitud inválida")
        assert codigo == 400
        assert resp.get_json() == {"error": {"codigo": 400, "mensaje": "Solicitud inválida"}}
        resp, _ = api_error(400, "Solicitud inválida", detalles={"campo": "requerido"})
        assert resp.get_json()["error"]["detalles"] == {"campo": "requerido"}


def test_un_error_no_controlado_responde_500_sin_traza(rutas_temporales, flask_app, client):
    """Verifica que un error no controlado responde 500 en JSON sin mostrar la traza."""
    flask_app.config["PROPAGATE_EXCEPTIONS"] = False
    resp = client.get("/api/_t/romper")
    assert_error(resp, 500)
    texto = resp.get_data(as_text=True)
    assert "Traceback" not in texto
    assert "fallo interno simulado" not in texto


def test_la_app_privada_no_cambia(client):
    """Verifica que fuera de /api los errores siguen en HTML y las rutas
    protegidas redirigen al login en vez de mostrarse sin sesión."""
    no_existe = client.get("/ruta-que-no-existe")
    assert no_existe.status_code == 404
    assert "text/html" in no_existe.content_type
    for ruta in ("/", "/usuarios/"):
        resp = client.get(ruta)
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/auth/login")


# --- Datos generales -------------------------------------------------------

@pytest.mark.parametrize(
    "ruta",
    ["/api/sectors", "/api/sectors/999999", "/api/menu-types", "/api/personnel-types", "/api/configuration"],
)
def test_los_datos_generales_exigen_token(client, ruta):
    """Verifica que sin token o con un token inventado se responde 401 (también antes que un 404)."""
    assert_error(client.get(ruta), 401)
    assert_error(client.get(ruta, headers=bearer("token-inventado")), 401)


@pytest.mark.parametrize(
    "rol,esperado",
    [("Servicio de Alimentacion", 200), ("Sector Comedor", 200), ("Jefe de Servicio", 403)],
)
def test_listado_de_sectores_segun_el_rol(flask_app, client, api_auth, rol, esperado):
    """Verifica que Servicio de Alimentación y Sector Comedor listan sectores y el Jefe de Servicio recibe 403."""
    sector_id = crear_sector(flask_app) if rol == "Jefe de Servicio" else None
    resp = client.get("/api/sectors", headers=api_auth(rol, sector_id=sector_id))
    if esperado == 403:
        assert_error(resp, 403)
        return
    assert resp.status_code == 200
    cuerpo = resp.get_json()
    assert cuerpo["total"] == len(cuerpo["items"]) > 0
    for sector in cuerpo["items"]:
        assert set(sector) == {"id", "nombre", "descripcion", "estado"}


def test_listado_de_sectores_filtra_por_estado(flask_app, client, api_auth):
    """Verifica que por defecto solo se listan sectores activos, que estado=todos incluye los inactivos y que otro valor da 400."""
    crear_sector(flask_app, "Sector Activo Test", activo=True)
    crear_sector(flask_app, "Sector Inactivo Test", activo=False)
    headers = api_auth("Servicio de Alimentacion")

    def listar(query=""):
        resp = client.get(f"/api/sectors{query}", headers=headers)
        assert resp.status_code == 200
        return {s["nombre"]: s for s in resp.get_json()["items"]}

    por_defecto = listar()
    assert "Sector Activo Test" in por_defecto
    assert "Sector Inactivo Test" not in por_defecto
    assert listar("?estado=activo").keys() == por_defecto.keys()
    todos = listar("?estado=todos")
    assert todos["Sector Activo Test"]["estado"] == "activo"
    assert todos["Sector Inactivo Test"]["estado"] == "inactivo"
    assert_error(client.get("/api/sectors?estado=cualquiera", headers=headers), 400)


def test_detalle_de_un_sector(flask_app, client, api_auth):
    """Verifica el detalle de un sector (incluso inactivo), el 404 si no existe y el 403 para el Jefe de Servicio."""
    activo = crear_sector(flask_app, "Sector Detalle", descripcion="Descripción de prueba")
    inactivo = crear_sector(flask_app, "Sector Inactivo Test", activo=False)
    headers = api_auth("Sector Comedor")

    resp = client.get(f"/api/sectors/{activo}", headers=headers)
    assert resp.status_code == 200
    sector = resp.get_json()
    assert sector["id"] == activo
    assert sector["nombre"] == "Sector Detalle"
    assert sector["descripcion"] == "Descripción de prueba"
    assert sector["estado"] == "activo"
    assert "fecha_creacion" in sector and "fecha_modificacion" in sector

    assert client.get(f"/api/sectors/{inactivo}", headers=headers).get_json()["estado"] == "inactivo"
    assert_error(client.get("/api/sectors/999999", headers=headers), 404)
    jefe = api_auth("Jefe de Servicio", sector_id=activo)
    assert_error(client.get(f"/api/sectors/{activo}", headers=jefe), 403)


@pytest.mark.parametrize("rol", ROLES_API)
def test_catalogos_para_los_tres_roles(flask_app, client, api_auth, rol):
    """Verifica que los tres roles consultan los tipos de menú y de personal con su contenido esperado."""
    sector_id = crear_sector(flask_app) if rol == "Jefe de Servicio" else None
    headers = api_auth(rol, sector_id=sector_id)
    menus = client.get("/api/menu-types", headers=headers)
    personal = client.get("/api/personnel-types", headers=headers)
    assert menus.status_code == personal.status_code == 200

    assert {t["nombre"] for t in menus.get_json()["items"]} == {"General", "Vegetariano", "Celiaco"}
    assert menus.get_json()["total"] == 3
    tipos = {t["nombre"]: t for t in personal.get_json()["items"]}
    assert tipos["Residente"]["requiere_sector"] is False
    assert tipos["Personal Fijo"]["requiere_sector"] is True


@pytest.mark.parametrize("rol", ROLES_API)
def test_configuracion_para_cualquier_rol(flask_app, client, api_auth, rol):
    """Verifica que cualquier usuario autenticado consulta la configuración, con cada valor en su tipo."""
    sector_id = crear_sector(flask_app) if rol == "Jefe de Servicio" else None
    resp = client.get("/api/configuration", headers=api_auth(rol, sector_id=sector_id))
    assert resp.status_code == 200
    cuerpo = resp.get_json()
    assert isinstance(cuerpo["items_por_pagina"], int) and cuerpo["items_por_pagina"] > 0
    assert isinstance(cuerpo["sitio_en_mantenimiento"], bool)
    assert isinstance(cuerpo["mensaje_mantenimiento"], str)


def test_configuracion_refleja_la_base_y_falla_si_no_esta_cargada(flask_app, client, api_auth):
    """Verifica que la configuración devuelta coincide con la guardada y que sin configuración cargada responde 500 en JSON."""
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        config = Configuration.obtener()
        config.items_por_pagina = 10
        config.sitio_en_mantenimiento = True
        config.mensaje_mantenimiento = "Volvemos pronto"
        db.session.commit()
    assert client.get("/api/configuration", headers=headers).get_json() == {
        "items_por_pagina": 10,
        "sitio_en_mantenimiento": True,
        "mensaje_mantenimiento": "Volvemos pronto",
    }

    with flask_app.app_context():
        Configuration.query.delete()
        db.session.commit()
    flask_app.config["PROPAGATE_EXCEPTIONS"] = False
    resp = client.get("/api/configuration", headers=headers)
    assert_error(resp, 500)
    assert "Traceback" not in resp.get_data(as_text=True)


@pytest.mark.parametrize(
    "ruta", ["/api/sectors", "/api/menu-types", "/api/personnel-types", "/api/configuration"]
)
def test_los_datos_generales_son_de_solo_lectura(client, api_auth, ruta):
    """Verifica que los datos generales no aceptan escritura (POST responde 405)."""
    assert_error(client.post(ruta, headers=api_auth("Sector Comedor"), json={}), 405)


# --- CORS ------------------------------------------------------------------

def _cliente_cors(monkeypatch, tmp_path, origenes):
    """Cliente de una app creada con API_CORS_ORIGINS definida (``None`` la deja sin definir)."""
    app = crear_app_con_entorno(monkeypatch, tmp_path, API_CORS_ORIGINS=origenes)
    return app.test_client()


def _preflight(client, origen, ruta="/api/auth/login", metodo="POST"):
    """Envía el pedido OPTIONS que hace el navegador antes de un pedido cross-origin."""
    return client.options(
        ruta,
        headers={
            "Origin": origen,
            "Access-Control-Request-Method": metodo,
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )


def test_cors_para_el_origen_permitido(monkeypatch, tmp_path):
    """Verifica que el origen permitido recibe los headers CORS, también en las respuestas de error."""
    client = _cliente_cors(monkeypatch, tmp_path, ORIGEN)
    pre = _preflight(client, ORIGEN)
    assert pre.status_code in (200, 204)
    assert pre.headers["Access-Control-Allow-Origin"] == ORIGEN
    metodos = pre.headers["Access-Control-Allow-Methods"].upper()
    assert all(metodo in metodos for metodo in ("GET", "POST", "PUT", "DELETE"))
    permitidos = pre.headers["Access-Control-Allow-Headers"].lower()
    assert "authorization" in permitidos and "content-type" in permitidos

    # El preflight a una ruta protegida no lleva token y no puede responder 401.
    protegida = _preflight(client, ORIGEN, ruta="/api/sectors", metodo="GET")
    assert protegida.status_code in (200, 204)
    assert protegida.headers["Access-Control-Allow-Origin"] == ORIGEN

    # Las respuestas reales y las de error también llevan CORS: si no, el front no puede leerlas.
    for ruta, codigo in (("/api/health", 200), ("/api/auth/me", 401), ("/api/no-existe", 404)):
        resp = client.get(ruta, headers={"Origin": ORIGEN})
        assert resp.status_code == codigo
        assert resp.headers["Access-Control-Allow-Origin"] == ORIGEN
        assert "Origin" in resp.headers.get("Vary", "")
        assert "Access-Control-Allow-Credentials" not in resp.headers


def test_cors_rechaza_otros_origenes_y_rutas_fuera_de_api(monkeypatch, tmp_path):
    """Verifica que un origen no permitido, un pedido sin Origin o una ruta fuera de /api no reciben CORS."""
    client = _cliente_cors(monkeypatch, tmp_path, ORIGEN)
    ajenos = [
        ORIGEN_AJENO,
        "http://localhost:5174",
        "https://localhost:5173",
        "http://localhost:5173.sitio-ajeno.example.com",
        "null",
    ]
    for origen in ajenos:
        assert "Access-Control-Allow-Origin" not in client.get("/api/health", headers={"Origin": origen}).headers
        assert "Access-Control-Allow-Origin" not in _preflight(client, origen).headers
    assert "Access-Control-Allow-Origin" not in client.get("/api/health").headers
    fuera = client.get("/ruta-que-no-existe", headers={"Origin": ORIGEN})
    assert "Access-Control-Allow-Origin" not in fuera.headers


@pytest.mark.parametrize(
    "valor,permitidos",
    [
        (None, {ORIGEN}),  # sin la variable: solo el servidor de desarrollo de Vite
        (f"{ORIGEN},{OTRO_ORIGEN}", {ORIGEN, OTRO_ORIGEN}),
        (f" {ORIGEN}/ , ,{OTRO_ORIGEN}", {ORIGEN, OTRO_ORIGEN}),  # espacios, vacíos y barra final
        ("", set()),  # vacía: CORS deshabilitado
    ],
)
def test_cors_segun_la_variable_de_entorno(monkeypatch, tmp_path, valor, permitidos):
    """Verifica que los orígenes permitidos salen de API_CORS_ORIGINS (con Vite por defecto)."""
    client = _cliente_cors(monkeypatch, tmp_path, valor)
    for origen in (ORIGEN, OTRO_ORIGEN, ORIGEN_AJENO):
        resp = client.get("/api/health", headers={"Origin": origen})
        if origen in permitidos:
            assert resp.headers["Access-Control-Allow-Origin"] == origen
        else:
            assert "Access-Control-Allow-Origin" not in resp.headers


@pytest.mark.parametrize("valor", ["*", f"{ORIGEN},*"])
def test_cors_no_admite_comodin(monkeypatch, tmp_path, valor):
    """Verifica que un comodín en API_CORS_ORIGINS impide arrancar la app."""
    with pytest.raises(ValueError, match="API_CORS_ORIGINS"):
        crear_app_con_entorno(monkeypatch, tmp_path, API_CORS_ORIGINS=valor)