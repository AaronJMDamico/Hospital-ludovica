"""Acceso a la API: tokens, login, logout, permisos por rol y alcance por sector."""
import json
import logging
from datetime import timedelta

import pytest
from flask import abort, g, jsonify

from app.database.models import User
from app.database.models.access_token import AccessToken
from app.extensions import db
from app.services.api.api_token import (
    emitir_token,
    extraer_token_bearer,
    hash_token,
    obtener_token_valido,
    revocar_token,
)
from app.utils.api.decorators import (
    api_permission_required,
    sector_del_jefe,
    token_required,
)
from tests.api.api_helpers import (  # noqa: F401
    ROLES_API,
    a_utc_naive,
    ahora_utc,
    api_auth,
    assert_error,
    bearer,
    contar_tokens,
    crear_app_con_entorno,
    crear_sector,
    expirar_tokens,
    login_api,
    modificar_usuario,
    obtener_token,
    tokens_de,
)
from tests.constantes import ADMIN_EMAIL, ADMIN_PASSWORD, PASSWORD

EMAIL = "api@test.com"
CAMPOS_USUARIO = {"id", "nombre", "apellido", "email", "rol", "sector"}
EMAIL_LARGO = "a" * 112 + "@test.com"  # 121 caracteres: pasa el máximo de 120

HEADERS_INVALIDOS = [
    {},
    {"Authorization": ""},
    {"Authorization": "Bearer"},
    {"Authorization": "Bearer token-inventado"},
    {"Authorization": "Basic dXNlcjpwYXNz"},
    {"Authorization": "Token abc"},
]


@pytest.fixture
def usuario(flask_app, make_user):
    """Usuario activo de prueba, con el contexto de la app abierto."""
    uid = make_user("Sector Comedor", email="tokens@test.com")
    with flask_app.app_context():
        yield db.session.get(User, uid)


# --- Tokens ----------------------------------------------------------------

def test_emitir_guarda_solo_el_hash_y_vence_a_las_8_horas(usuario):
    """Verifica que se guarda solo el hash del token, que vence a las 8 horas y que cada uno es distinto."""
    token, registro = emitir_token(usuario)
    assert len(token) >= 32
    assert registro.token_hash == hash_token(token)
    assert registro.token_hash != token
    assert token not in db.session.scalars(db.select(AccessToken.token_hash)).all()
    duracion = registro.fecha_expiracion - registro.fecha_creacion
    assert abs(duracion - timedelta(hours=8)) < timedelta(seconds=1)

    otro_token, otro_registro = emitir_token(usuario)
    assert otro_token != token
    assert otro_registro.id != registro.id


@pytest.mark.parametrize("horas", [2, 0.5])
def test_emitir_usa_el_ttl_configurado(flask_app, usuario, horas):
    """Verifica que el vencimiento sale de la configuración API_TOKEN_TTL_HOURS."""
    flask_app.config["API_TOKEN_TTL_HOURS"] = horas
    _, registro = emitir_token(usuario)
    duracion = registro.fecha_expiracion - registro.fecha_creacion
    assert abs(duracion - timedelta(hours=horas)) < timedelta(seconds=1)


def test_token_valido_devuelve_el_registro_y_las_entradas_basura_no(usuario):
    """Verifica que un token vigente devuelve su registro y usuario, y que cualquier otra entrada devuelve None."""
    token, registro = emitir_token(usuario)
    encontrado = obtener_token_valido(token)
    assert encontrado.id == registro.id
    assert encontrado.usuario.id == usuario.id
    for basura in (None, "", "   ", "no-existe", 123, token + "x", registro.token_hash):
        assert obtener_token_valido(basura) is None


@pytest.mark.parametrize("motivo", ["vencido", "revocado", "usuario bloqueado"])
def test_token_deja_de_valer(usuario, motivo):
    """Verifica que un token vencido, revocado o de un usuario bloqueado deja de ser válido."""
    token, registro = emitir_token(usuario)
    assert obtener_token_valido(token) is not None
    if motivo == "vencido":
        registro.fecha_expiracion = ahora_utc() - timedelta(seconds=1)
        db.session.commit()
    elif motivo == "revocado":
        revocar_token(registro)
    else:
        usuario.activo = False
        db.session.commit()
    assert obtener_token_valido(token) is None


def test_revocar_es_idempotente_y_solo_afecta_a_ese_token(usuario):
    """Verifica que revocar dos veces no falla y que los demás tokens del usuario siguen vigentes."""
    t1, r1 = emitir_token(usuario)
    t2, _ = emitir_token(usuario)
    revocar_token(r1)
    revocar_token(r1)
    assert obtener_token_valido(t1) is None
    assert obtener_token_valido(t2) is not None


@pytest.mark.parametrize(
    "encabezado,esperado",
    [
        ("Bearer abc123", "abc123"),
        ("bearer AbC-_x", "AbC-_x"),
        ("  Bearer abc123  ", "abc123"),
        (None, None),
        ("", None),
        ("Bearer", None),
        ("Basic abc123", None),
        ("Bearer abc def", None),
        ("Bearerabc123", None),
    ],
)
def test_extraer_token_bearer(encabezado, esperado):
    """Verifica que el token se extrae del header Authorization solo con el esquema Bearer."""
    assert extraer_token_bearer(encabezado) == esperado


@pytest.mark.parametrize("valor,esperado", [(None, 8), ("2", 2), ("1.5", 1.5), (" 12 ", 12)])
def test_ttl_se_toma_del_entorno(monkeypatch, tmp_path, valor, esperado):
    """Verifica que el TTL de los tokens se lee del entorno y vale 8 horas por defecto."""
    app = crear_app_con_entorno(monkeypatch, tmp_path, API_TOKEN_TTL_HOURS=valor)
    assert app.config["API_TOKEN_TTL_HOURS"] == esperado


@pytest.mark.parametrize("valor", ["abc", "0", "-1", "", "nan", "inf"])
def test_ttl_invalido_hace_fallar_el_arranque(monkeypatch, tmp_path, valor):
    """Verifica que un TTL que no es un número positivo impide arrancar la app."""
    with pytest.raises(ValueError, match="API_TOKEN_TTL_HOURS"):
        crear_app_con_entorno(monkeypatch, tmp_path, API_TOKEN_TTL_HOURS=valor)


# --- Login -----------------------------------------------------------------

@pytest.mark.parametrize("rol", ROLES_API)
def test_login_ok_por_rol(flask_app, client, make_user, rol):
    """Verifica que cada rol operativo inicia sesión y recibe un token y su usuario sin datos sensibles."""
    sector_id = crear_sector(flask_app, "Sector API") if rol == "Jefe de Servicio" else None
    make_user(rol, email=EMAIL, sector_id=sector_id)
    resp = login_api(client, EMAIL)
    assert resp.status_code == 200
    assert "application/json" in resp.content_type

    cuerpo = resp.get_json()
    assert cuerpo["tipo"] == "Bearer"
    assert cuerpo["expira"].endswith("Z")
    assert a_utc_naive(cuerpo["expira"]) > ahora_utc()
    usuario = cuerpo["usuario"]
    assert set(usuario) == CAMPOS_USUARIO
    assert usuario["email"] == EMAIL
    assert set(usuario["rol"]) == {"id", "nombre"}
    assert usuario["rol"]["nombre"] == rol
    if rol == "Jefe de Servicio":
        assert usuario["sector"] == {"id": sector_id, "nombre": "Sector API"}
    else:
        assert usuario["sector"] is None

    # No se expone la contraseña, su hash ni el DNI (el token es aleatorio y se excluye).
    with flask_app.app_context():
        dni = User.find_by_email(EMAIL).dni
    texto = json.dumps({k: v for k, v in cuerpo.items() if k != "token"}).lower()
    for prohibido in ("password", "hash", dni):
        assert prohibido not in texto

    # En la base queda el hash del token, no el token.
    filas = tokens_de(flask_app, EMAIL)
    assert len(filas) == 1
    assert filas[0][0] != cuerpo["token"]
    assert filas[0][1] is False


def test_login_normaliza_el_email(client, make_user):
    """Verifica que el email se normaliza (espacios y mayúsculas) al iniciar sesión."""
    make_user("Sector Comedor", email=EMAIL)
    assert login_api(client, "  API@Test.COM ").status_code == 200


@pytest.mark.parametrize(
    "cuerpo,campo",
    [
        ([], "cuerpo"),
        ("texto", "cuerpo"),
        ({"email": EMAIL}, "password"),
        ({"password": "x"}, "email"),
        ({"email": "", "password": "x"}, "email"),
        ({"email": 123, "password": "x"}, "email"),
        ({"email": EMAIL, "password": ["x"]}, "password"),
        ({"email": EMAIL_LARGO, "password": "x"}, "email"),
        ({"email": "a\x00b@test.com", "password": "x"}, "email"),
        ({"email": EMAIL, "password": "x" * 129}, "password"),
    ],
)
def test_login_con_datos_invalidos_responde_400(client, cuerpo, campo):
    """Verifica que un body inválido responde 400 e indica en detalles el campo con error."""
    resp = client.post("/api/auth/login", json=cuerpo)
    assert campo in assert_error(resp, 400)["error"]["detalles"]


@pytest.mark.parametrize(
    "datos,tipo", [("{roto", "application/json"), ("no es json", "text/plain")]
)
def test_login_con_body_que_no_es_json_se_rechaza(client, datos, tipo):
    """Verifica que un body que no es JSON válido se rechaza con el formato común de error."""
    resp = client.post("/api/auth/login", data=datos, content_type=tipo)
    assert resp.status_code in (400, 415)
    assert_error(resp, resp.status_code)


def test_login_acepta_los_largos_maximos(client, make_user):
    """Verifica que 120 caracteres de email y 128 de contraseña son válidos (llegan a las credenciales)."""
    make_user("Sector Comedor", email=EMAIL)
    assert_error(login_api(client, "a" * 111 + "@test.com", "x" * 128), 401)
    assert_error(login_api(client, EMAIL, "x" * 128), 401)


def test_login_con_credenciales_incorrectas_responde_401(flask_app, client, make_user):
    """Verifica que clave incorrecta y email inexistente dan 401 con el mismo mensaje y sin emitir token."""
    make_user("Sector Comedor", email=EMAIL)
    mala = assert_error(login_api(client, EMAIL, "otra-clave-123"), 401)
    inexistente = assert_error(login_api(client, "nadie@test.com"), 401)
    assert mala["error"]["mensaje"] == inexistente["error"]["mensaje"]
    assert contar_tokens(flask_app) == 0


@pytest.mark.parametrize("quien", ["bloqueado"])
def test_login_sin_acceso_responde_403_sin_token(flask_app, client, make_user, quien):
    """Verifica que un usuario bloqueado recibe 403 y que con clave incorrecta no se revela."""
    make_user("Sector Comedor", email=EMAIL, activo=False)
    email, clave = EMAIL, PASSWORD
    assert_error(login_api(client, email, clave), 403)
    assert_error(login_api(client, email, "otra-clave-123"), 401)
    assert contar_tokens(flask_app) == 0


def test_login_administrador_tiene_acceso_a_la_api(client):
    """El Administrador está en ROLES_API: puede iniciar sesión y obtener token."""
    resp = login_api(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert resp.status_code == 200
    assert resp.get_json()["token"]


def test_login_es_publico_y_no_usa_la_sesion_web(flask_app, client, make_user):
    """Verifica que el login ignora Authorization, no exige CSRF y no genera cookies ni sesión."""
    flask_app.config["WTF_CSRF_ENABLED"] = True
    make_user("Sector Comedor", email=EMAIL)
    resp = client.post(
        "/api/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
        headers={"Authorization": "Bearer token-inventado"},
    )
    assert resp.status_code == 200
    assert resp.headers.getlist("Set-Cookie") == []
    with client.session_transaction() as sess:
        assert "user_id" not in sess
    # Control: la app privada sigue exigiendo CSRF (redirige al login con flash).
    resp = client.post("/auth/login", data={"email": EMAIL, "password": PASSWORD})
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/auth/login")


# --- Logout y /me ----------------------------------------------------------

def test_flujo_login_me_logout(flask_app, client, make_user):
    """Verifica el flujo completo: /me devuelve el usuario, el logout revoca solo ese token y /me deja de funcionar."""
    sector_id = crear_sector(flask_app, "Sector Flujo")
    make_user("Jefe de Servicio", email=EMAIL, sector_id=sector_id)
    login = login_api(client, EMAIL).get_json()
    sesion_1 = bearer(login["token"])
    sesion_2 = bearer(obtener_token(client, EMAIL))

    me = client.get("/api/auth/me", headers=sesion_1)
    assert me.status_code == 200
    assert me.get_json() == login["usuario"]

    resp = client.post("/api/auth/logout", headers=sesion_1)
    assert resp.status_code == 200
    assert resp.get_json() == {"mensaje": "Sesión cerrada correctamente."}
    assert_error(client.get("/api/auth/me", headers=sesion_1), 401)
    assert_error(client.post("/api/auth/logout", headers=sesion_1), 401)
    assert client.get("/api/auth/me", headers=sesion_2).status_code == 200

    filas = tokens_de(flask_app, EMAIL)
    assert [revocado for _, revocado in filas] == [True, False]


def test_401_con_el_mismo_mensaje_para_todos_los_motivos(flask_app, client, make_user):
    """Verifica que sin token, token inválido, vencido, revocado o de usuario bloqueado se responde 401 con un único mensaje."""
    make_user("Sector Comedor", email=EMAIL)
    vencido = obtener_token(client, EMAIL)
    expirar_tokens(flask_app)
    revocado = obtener_token(client, EMAIL)
    client.post("/api/auth/logout", headers=bearer(revocado))
    make_user("Sector Comedor", email="bloqueado@test.com")
    bloqueado = obtener_token(client, "bloqueado@test.com")
    modificar_usuario(flask_app, "bloqueado@test.com", activo=False)

    mensajes = set()
    for headers in HEADERS_INVALIDOS + [bearer(vencido), bearer(revocado), bearer(bloqueado)]:
        for resp in (
            client.get("/api/auth/me", headers=headers),
            client.post("/api/auth/logout", headers=headers),
        ):
            mensajes.add(assert_error(resp, 401)["error"]["mensaje"])
    assert len(mensajes) == 1

    # La autenticación va antes de leer el body.
    resp = client.post("/api/auth/logout", data="{roto", content_type="application/json")
    assert_error(resp, 401)


def test_la_sesion_web_no_autentica_en_la_api(client, make_user):
    """Verifica que una sesión de la app privada no autentica en la API (solo token Bearer)."""
    uid = make_user("Sector Comedor", email=EMAIL)
    with client.session_transaction() as sess:
        sess["user_id"] = uid
    assert_error(client.get("/api/auth/me"), 401)


def test_los_logs_no_incluyen_secretos(flask_app, client, make_user, caplog):
    """Verifica que se registran los eventos de login y logout sin incluir tokens ni contraseñas."""
    caplog.set_level(logging.INFO, logger=flask_app.logger.name)
    make_user("Sector Comedor", email=EMAIL)
    token = obtener_token(client, EMAIL)
    client.post("/api/auth/logout", headers=bearer(token))
    login_api(client, EMAIL, "clave-mala-123")

    assert caplog.records
    for secreto in (token, PASSWORD, "clave-mala-123"):
        assert secreto not in caplog.text


# --- Permisos y alcance por sector -----------------------------------------

RUTAS = (
    "/api/_t/solo-token",
    "/api/_t/con-permiso",
    "/api/_t/solo-permiso",
    "/api/_t/con-regla",
    "/api/_t/alcance",
)
RUTAS_CON_PERMISO = ("/api/_t/con-permiso", "/api/_t/solo-permiso")


@pytest.fixture
def rutas_temporales(flask_app):
    """Registra rutas de prueba protegidas con los decoradores (antes del primer request)."""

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

    vistas = {
        "solo-token": solo_token,
        "con-permiso": con_permiso,
        "solo-permiso": solo_permiso,
        "con-regla": con_regla,
        "alcance": alcance,
    }
    for nombre, vista in vistas.items():
        flask_app.add_url_rule(
            f"/api/_t/{nombre}", endpoint=f"t_{nombre.replace('-', '_')}", view_func=vista
        )


@pytest.mark.parametrize("ruta", RUTAS)
def test_rutas_protegidas_exigen_token(rutas_temporales, client, ruta):
    """Verifica que sin token o con un token inventado responde 401, antes que el 403 o las reglas de la vista."""
    assert_error(client.get(ruta), 401)
    assert_error(client.get(ruta, headers=bearer("token-inventado")), 401)


def test_token_valido_expone_el_usuario_y_llega_a_la_regla_de_negocio(rutas_temporales, client, api_auth):
    """Verifica que con token válido se conoce al usuario autenticado y se ejecutan las reglas de la vista."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    assert client.get("/api/_t/solo-token", headers=headers).get_json() == {"email": EMAIL}
    assert_error(client.get("/api/_t/con-regla", headers=headers), 409)


@pytest.mark.parametrize(
    "rol,esperado",
    [("Jefe de Servicio", 403), ("Servicio de Alimentacion", 200), ("Sector Comedor", 200)],
)
def test_permiso_segun_el_rol(rutas_temporales, flask_app, client, api_auth, rol, esperado):
    """Verifica que el permiso sector_index lo tienen Servicio de Alimentación y Sector Comedor, y no el Jefe de Servicio."""
    sector_id = crear_sector(flask_app) if rol == "Jefe de Servicio" else None
    headers = api_auth(rol, sector_id=sector_id)
    for ruta in RUTAS_CON_PERMISO:
        resp = client.get(ruta, headers=headers)
        assert resp.status_code == esperado
        if esperado == 403:
            assert_error(resp, 403)


def test_rol_que_pierde_el_acceso_recibe_403(rutas_temporales, flask_app, client, api_auth):
    """Verifica que si el usuario es bloqueado su token deja de funcionar (401)."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    assert client.get("/api/_t/solo-token", headers=headers).status_code == 200
    modificar_usuario(flask_app, EMAIL, activo=False)
    assert_error(client.get("/api/_t/solo-token", headers=headers), 401)
    assert_error(client.get("/api/auth/me", headers=headers), 401)


def test_el_sector_del_jefe_sale_del_token_y_no_del_cliente(rutas_temporales, flask_app, client, api_auth):
    """Verifica que el sector del Jefe de Servicio sale del usuario autenticado y que los demás roles no tienen alcance por sector."""
    propio = crear_sector(flask_app, "Sector Propio")
    ajeno = crear_sector(flask_app, "Sector Ajeno")
    jefe = api_auth("Jefe de Servicio", sector_id=propio)
    resp = client.get(f"/api/_t/alcance?sector_id={ajeno}", headers=jefe)
    assert resp.get_json() == {"sector_id": propio}
    for rol in ("Servicio de Alimentacion", "Sector Comedor"):
        resp = client.get("/api/_t/alcance", headers=api_auth(rol))
        assert resp.get_json() == {"sector_id": None}


def test_jefe_sin_sector_recibe_403(rutas_temporales, client, api_auth):
    """Verifica que un Jefe de Servicio sin sector asignado recibe 403 y no acceso a todos los sectores."""
    headers = api_auth("Jefe de Servicio", sector_id=None)
    assert_error(client.get("/api/_t/alcance", headers=headers), 403)