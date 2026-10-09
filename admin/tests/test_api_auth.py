"""Login, logout y consulta del usuario autenticado en la API."""


import json
import logging
import pytest

 
from app.database.models.user import User
from tests.api_helpers import (  # noqa: F401
    ROLES_API,
    a_utc_naive,
    ahora_utc,
    api_auth,
    assert_error,
    bearer,
    cambiar_activo,
    contar_tokens,
    crear_sector,
    expirar_tokens,
    login_api,
    nombre_de,
    obtener_token,
    tokens_de,
)
from tests.constantes import ADMIN_EMAIL, ADMIN_PASSWORD, PASSWORD


EMAIL = "api@test.com"
CAMPOS_USUARIO = {"id", "nombre", "apellido", "email", "rol", "sector"}

HEADERS_INVALIDOS = [
    {},
    {"Authorization": ""},
    {"Authorization": "Bearer"},
    {"Authorization": "Bearer "},
    {"Authorization": "Bearer token-inventado"},
    {"Authorization": "Basic dXNlcjpwYXNz"},
    {"Authorization": "Token abc"},
]


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol", ROLES_API)
def test_login_ok_por_rol(client, make_user, rol):
    """Cada rol operativo puede iniciar sesión y recibe un token Bearer."""
    make_user(rol, email=EMAIL)
    resp = login_api(client, EMAIL)
    assert resp.status_code == 200
    assert "application/json" in resp.content_type
    cuerpo = resp.get_json()
    assert isinstance(cuerpo["token"], str) and len(cuerpo["token"]) >= 32
    assert cuerpo["tipo"] == "Bearer"
    assert cuerpo["expira"]
    assert cuerpo["usuario"]["email"] == EMAIL
    assert nombre_de(cuerpo["usuario"]["rol"]) == rol


def test_login_no_expone_datos_sensibles(client, make_user):
    """La respuesta del login no incluye contraseña ni hash."""
    make_user("Sector Comedor", email=EMAIL)
    cuerpo = login_api(client, EMAIL).get_json()
    cuerpo.pop("token")  # es aleatorio: se excluye para que el chequeo de texto no sea azaroso
    texto = json.dumps(cuerpo).lower()
    assert "password" not in texto
    assert "hash" not in texto
    assert PASSWORD.lower() not in texto


def test_login_normaliza_el_email(client, make_user):
    """El email se normaliza (espacios y mayúsculas), igual que en el login web."""
    make_user("Sector Comedor", email=EMAIL)
    assert login_api(client, "  API@Test.COM ").status_code == 200


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},
        {"email": EMAIL},
        {"password": "x"},
        {"email": "", "password": ""},
        {"email": 123, "password": "x"},
        {"email": EMAIL, "password": ["x"]},
        [],
        "texto",
    ],
)
def test_login_body_invalido_400(client, cuerpo):
    """Faltan campos o tienen tipo incorrecto: 400 en el formato común."""
    resp = client.post("/api/auth/login", json=cuerpo)
    assert_error(resp, 400)


def test_login_json_malformado_400(client):
    """Un JSON roto responde 400."""
    resp = client.post(
        "/api/auth/login", data="{roto", content_type="application/json"
    )
    assert_error(resp, 400)


def test_login_sin_json_400_o_415(client):
    """Un body que no es JSON se rechaza (400 o 415) y en formato JSON."""
    resp = client.post("/api/auth/login", data="no es json", content_type="text/plain")
    assert resp.status_code in (400, 415)
    assert_error(resp, resp.status_code)


def test_login_credenciales_incorrectas_401(flask_app, client, make_user):
    """Clave mala y email inexistente dan 401 con el mismo mensaje y sin token."""
    make_user("Sector Comedor", email=EMAIL)
    mala = login_api(client, EMAIL, "otra-clave-123")
    inexistente = login_api(client, "nadie@test.com")
    assert_error(mala, 401)
    assert_error(inexistente, 401)
    assert mala.get_json()["error"]["mensaje"] == inexistente.get_json()["error"]["mensaje"]
    assert "token" not in mala.get_json()
    assert contar_tokens(flask_app) == 0


def test_login_usuario_bloqueado_403(flask_app, client, make_user):
    """Un usuario bloqueado no puede iniciar sesión y no se emite token."""
    make_user("Sector Comedor", email=EMAIL, activo=False)
    assert_error(login_api(client, EMAIL), 403)
    assert contar_tokens(flask_app) == 0


def test_login_bloqueado_con_clave_mala_401(client, make_user):
    """Con clave incorrecta no se revela que la cuenta está bloqueada (igual que el login web)."""
    make_user("Sector Comedor", email=EMAIL, activo=False)
    assert_error(login_api(client, EMAIL, "otra-clave-123"), 401)


def test_login_administrador_403(flask_app, client):
    """La API es para los tres roles operativos: el Administrador queda afuera."""
    assert_error(login_api(client, ADMIN_EMAIL, ADMIN_PASSWORD), 403)
    assert contar_tokens(flask_app) == 0


def test_login_solo_acepta_post(client):
    """GET al login responde 405 en JSON."""
    assert_error(client.get("/api/auth/login"), 405)


def test_login_post_exento_de_csrf(flask_app, client, make_user):
    """Con CSRF activado, un POST JSON a /api no es rechazado por falta de token."""
    flask_app.config["WTF_CSRF_ENABLED"] = True
    make_user("Sector Comedor", email=EMAIL)
    assert login_api(client, EMAIL).status_code == 200
    # Control: la app privada sigue exigiendo CSRF.
    assert client.post("/auth/login", data={"email": EMAIL, "password": PASSWORD}).status_code == 400


# ---------------------------------------------------------------------------
# Token: emisión, almacenamiento y expiración
# ---------------------------------------------------------------------------


def test_token_se_guarda_hasheado(flask_app, client, make_user):
    """En la base se guarda el hash, nunca el token en texto plano."""
    make_user("Sector Comedor", email=EMAIL)
    token = obtener_token(client, EMAIL)
    filas = tokens_de(flask_app, EMAIL)
    assert len(filas) == 1
    token_hash, revocado, _, vence = filas[0]
    assert token_hash != token
    assert token not in token_hash
    assert len(token_hash) >= 32
    assert revocado is False
    assert vence > ahora_utc()


def test_expira_coincide_con_la_base(flask_app, client, make_user):
    """El ``expira`` de la respuesta coincide con la fecha guardada y es razonable."""
    make_user("Sector Comedor", email=EMAIL)
    cuerpo = login_api(client, EMAIL).get_json()
    vence = tokens_de(flask_app, EMAIL)[0][3]
    assert abs((a_utc_naive(cuerpo["expira"]) - vence).total_seconds()) < 5
    segundos = (vence - ahora_utc()).total_seconds()
    assert 0 < segundos <= 24 * 3600


def test_cada_login_emite_un_token_distinto(flask_app, client, make_user):
    """Dos logins generan dos tokens distintos y dos filas."""
    make_user("Sector Comedor", email=EMAIL)
    t1 = obtener_token(client, EMAIL)
    t2 = obtener_token(client, EMAIL)
    assert t1 != t2
    assert len(tokens_de(flask_app, EMAIL)) == 2


# ---------------------------------------------------------------------------
# GET /api/auth/me
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol", ("Servicio de Alimentacion", "Sector Comedor"))
def test_me_roles_sin_sector(client, api_auth, rol):
    """Los roles sin sector reciben ``sector: null`` y los datos del usuario."""
    resp = client.get("/api/auth/me", headers=api_auth(rol, email=EMAIL))
    assert resp.status_code == 200
    cuerpo = resp.get_json()
    assert cuerpo["email"] == EMAIL
    assert nombre_de(cuerpo["rol"]) == rol
    for campo in ("id", "nombre", "apellido"):
        assert campo in cuerpo
    assert cuerpo["sector"] is None


def test_me_jefe_incluye_su_sector(flask_app, client, api_auth):
    """El Jefe de Servicio recibe el sector asociado."""
    sector_id = crear_sector(flask_app, "Sector API")
    headers = api_auth("Jefe de Servicio", email=EMAIL, sector_id=sector_id)
    cuerpo = client.get("/api/auth/me", headers=headers).get_json()
    assert nombre_de(cuerpo["rol"]) == "Jefe de Servicio"
    assert cuerpo["sector"]["id"] == sector_id
    assert cuerpo["sector"]["nombre"] == "Sector API"


def test_me_no_expone_datos_sensibles(client, api_auth):
    """/me nunca incluye la contraseña ni su hash."""
    resp = client.get("/api/auth/me", headers=api_auth("Sector Comedor"))
    texto = resp.get_data(as_text=True).lower()
    assert "password" not in texto
    assert "hash" not in texto


@pytest.mark.parametrize("headers", HEADERS_INVALIDOS)
def test_me_sin_token_valido_401(client, headers):
    """Falta el token o tiene un formato inválido: 401."""
    assert_error(client.get("/api/auth/me", headers=headers), 401)


def test_me_token_vencido_401(flask_app, client, api_auth):
    """Un token vencido responde 401."""
    headers = api_auth("Sector Comedor")
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    expirar_tokens(flask_app)
    assert_error(client.get("/api/auth/me", headers=headers), 401)


def test_me_usuario_bloqueado_despues_del_login_401(flask_app, client, api_auth):
    """Si bloquean al usuario, su token deja de servir aunque no haya vencido."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    cambiar_activo(flask_app, EMAIL, False)
    assert_error(client.get("/api/auth/me", headers=headers), 401)


def test_me_no_acepta_la_sesion_web(client, make_user):
    """Una sesión de la app privada no autentica en la API (solo Bearer)."""
    uid = make_user("Sector Comedor", email=EMAIL)
    with client.session_transaction() as sess:
        sess["user_id"] = uid
    assert_error(client.get("/api/auth/me"), 401)


# ---------------------------------------------------------------------------
# POST /api/auth/logout
# ---------------------------------------------------------------------------


def test_logout_revoca_el_token(flask_app, client, api_auth):
    """Después del logout el mismo token da 401 y queda marcado como revocado."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    resp = client.post("/api/auth/logout", headers=headers)
    assert resp.status_code in (200, 204)
    assert_error(client.get("/api/auth/me", headers=headers), 401)
    assert tokens_de(flask_app, EMAIL)[0][1] is True


def test_logout_dos_veces_401(client, api_auth):
    """El segundo logout con el mismo token ya no está autenticado."""
    headers = api_auth("Sector Comedor")
    client.post("/api/auth/logout", headers=headers)
    assert_error(client.post("/api/auth/logout", headers=headers), 401)


def test_logout_revoca_solo_el_token_usado(client, make_user):
    """Cerrar una sesión no invalida las otras sesiones del mismo usuario."""
    make_user("Sector Comedor", email=EMAIL)
    t1 = bearer(obtener_token(client, EMAIL))
    t2 = bearer(obtener_token(client, EMAIL))
    client.post("/api/auth/logout", headers=t1)
    assert client.get("/api/auth/me", headers=t1).status_code == 401
    assert client.get("/api/auth/me", headers=t2).status_code == 200


@pytest.mark.parametrize("headers", HEADERS_INVALIDOS)
def test_logout_sin_token_valido_401(client, headers):
    """El logout también exige un token válido."""
    assert_error(client.post("/api/auth/logout", headers=headers), 401)


def test_logout_solo_acepta_post(client, api_auth):
    """GET al logout responde 405 (con token válido, para no confundirlo con un 401)."""
    assert_error(client.get("/api/auth/logout", headers=api_auth("Sector Comedor")), 405)


# ---------------------------------------------------------------------------
# Estructura del usuario (login y /me)
# ---------------------------------------------------------------------------


def test_usuario_tiene_estructura_exacta(flask_app, client, make_user):
    """Login y /me devuelven exactamente los mismos campos, con rol y sector como objetos."""
    sector_id = crear_sector(flask_app, "Sector Estructura")
    make_user("Jefe de Servicio", email=EMAIL, sector_id=sector_id)
    login = login_api(client, EMAIL).get_json()
    me = client.get("/api/auth/me", headers=bearer(login["token"])).get_json()
    for usuario in (login["usuario"], me):
        assert set(usuario) == CAMPOS_USUARIO
        assert set(usuario["rol"]) == {"id", "nombre"}
        assert usuario["rol"]["nombre"] == "Jefe de Servicio"
        assert set(usuario["sector"]) == {"id", "nombre"}
        assert usuario["sector"]["id"] == sector_id
        assert usuario["sector"]["nombre"] == "Sector Estructura"


def test_login_y_me_devuelven_lo_mismo(client, make_user):
    """Se serializa con la misma función: el usuario del login es idéntico al de /me."""
    make_user("Servicio de Alimentacion", email=EMAIL)
    login = login_api(client, EMAIL).get_json()
    me = client.get("/api/auth/me", headers=bearer(login["token"])).get_json()
    assert login["usuario"] == me


@pytest.mark.parametrize("rol", ROLES_API)
def test_sector_es_null_si_el_usuario_no_tiene(client, make_user, rol):
    """Sin sector asociado, ``sector`` es null (también si un Jefe quedó sin sector)."""
    make_user(rol, email=EMAIL)
    login = login_api(client, EMAIL).get_json()
    assert login["usuario"]["sector"] is None
    me = client.get("/api/auth/me", headers=bearer(login["token"])).get_json()
    assert me["sector"] is None


def test_no_se_expone_el_dni(flask_app, client, make_user):
    """El DNI no forma parte de la respuesta del login ni de /me."""
    make_user("Sector Comedor", email=EMAIL)
    with flask_app.app_context():
        dni = User.find_by_email(EMAIL).dni
    resp_login = login_api(client, EMAIL)
    token = resp_login.get_json()["token"]
    resp_me = client.get("/api/auth/me", headers=bearer(token))
    for resp in (resp_login, resp_me):
        assert dni not in resp.get_data(as_text=True)
        assert "dni" not in resp.get_json().get("usuario", resp.get_json())


def test_expira_es_utc_con_z(client, make_user):
    """``expira`` va en ISO 8601 UTC terminado en Z."""
    make_user("Sector Comedor", email=EMAIL)
    assert login_api(client, EMAIL).get_json()["expira"].endswith("Z")


# ---------------------------------------------------------------------------
# Login: validaciones y orden de reglas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "cuerpo,campo",
    [
        ({"email": "", "password": "x"}, "email"),
        ({"email": EMAIL}, "password"),
        ({"password": "x"}, "email"),
        ({"email": 123, "password": "x"}, "email"),
        ({"email": EMAIL, "password": ["x"]}, "password"),
        ({"email": EMAIL, "password": ""}, "password"),
    ],
)
def test_login_400_informa_el_campo_con_error(client, cuerpo, campo):
    """El 400 incluye ``detalles`` indicando qué campo falló."""
    resp = client.post("/api/auth/login", json=cuerpo)
    detalles = assert_error(resp, 400)["error"]["detalles"]
    assert campo in detalles


@pytest.mark.parametrize(
    "email",
    [
        "a" * 112 + "@test.com",  # 121 caracteres
        "a\x00b@test.com",
        "a\tb@test.com",
    ],
)
def test_login_email_invalido_400(client, email):
    """Email demasiado largo o con caracteres de control: 400."""
    assert_error(login_api(client, email), 400)


def test_login_password_demasiado_larga_400(client):
    """Más de 128 caracteres de contraseña: 400."""
    assert_error(login_api(client, EMAIL, "x" * 129), 400)


def test_login_limites_exactos_son_validos(client, make_user):
    """Con 120 caracteres de email y 128 de clave el body es válido (llega a 401)."""
    make_user("Sector Comedor", email=EMAIL)
    assert_error(login_api(client, "a" * 111 + "@test.com", "x" * 128), 401)
    assert_error(login_api(client, EMAIL, "x" * 128), 401)


def test_login_administrador_con_clave_mala_401(client):
    """Con clave incorrecta no se revela el rol: 401 y no 403."""
    assert_error(login_api(client, ADMIN_EMAIL, "otra-clave-123"), 401)


@pytest.mark.parametrize(
    "authorization", ["Bearer token-inventado", "Basic abc", "basura"]
)
def test_login_ignora_el_header_authorization(client, make_user, authorization):
    """El login es público: un Authorization (válido o basura) no lo afecta."""
    make_user("Sector Comedor", email=EMAIL)
    resp = client.post(
        "/api/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
        headers={"Authorization": authorization},
    )
    assert resp.status_code == 200


def test_login_no_usa_la_sesion_web(client, make_user):
    """El login no setea cookies ni guarda nada en la sesión de la app privada."""
    make_user("Sector Comedor", email=EMAIL)
    resp = login_api(client, EMAIL)
    assert resp.status_code == 200
    assert resp.headers.getlist("Set-Cookie") == []
    with client.session_transaction() as sess:
        assert "user_id" not in sess


# ---------------------------------------------------------------------------
# /me y /logout: 401 uniforme y orden de reglas
# ---------------------------------------------------------------------------


def test_me_devuelve_el_usuario_de_cada_token(client, make_user):
    """Con dos usuarios, cada token devuelve a su dueño."""
    make_user("Sector Comedor", email="uno@test.com")
    make_user("Servicio de Alimentacion", email="dos@test.com")
    t1 = bearer(obtener_token(client, "uno@test.com"))
    t2 = bearer(obtener_token(client, "dos@test.com"))
    assert client.get("/api/auth/me", headers=t1).get_json()["email"] == "uno@test.com"
    assert client.get("/api/auth/me", headers=t2).get_json()["email"] == "dos@test.com"


def test_mismo_mensaje_401_para_todos_los_motivos(flask_app, client, make_user):
    """Sin header, esquema incorrecto, token inventado, vencido, revocado o bloqueado:
    /me y /logout responden 401 con exactamente el mismo mensaje."""
    make_user("Sector Comedor", email=EMAIL)
    token_vencido = obtener_token(client, EMAIL)
    expirar_tokens(flask_app)
    token_revocado = obtener_token(client, EMAIL)
    client.post("/api/auth/logout", headers=bearer(token_revocado))

    make_user("Sector Comedor", email="bloqueado@test.com")
    token_bloqueado = obtener_token(client, "bloqueado@test.com")
    cambiar_activo(flask_app, "bloqueado@test.com", False)

    todos = HEADERS_INVALIDOS + [
        bearer(token_vencido),
        bearer(token_revocado),
        bearer(token_bloqueado),
    ]
    mensajes = set()
    for headers in todos:
        for resp in (
            client.get("/api/auth/me", headers=headers),
            client.post("/api/auth/logout", headers=headers),
        ):
            mensajes.add(assert_error(resp, 401)["error"]["mensaje"])
    assert len(mensajes) == 1


def test_logout_autentica_antes_de_leer_el_body(client):
    """Sin token gana el 401, aunque el body sea inválido."""
    resp = client.post(
        "/api/auth/logout", data="{roto", content_type="application/json"
    )
    assert_error(resp, 401)


def test_logout_responde_el_mensaje_y_conserva_la_fila(flask_app, client, api_auth):
    """El logout responde 200 con el mensaje esperado y no borra el token (queda revocado)."""
    headers = api_auth("Sector Comedor", email=EMAIL)
    resp = client.post("/api/auth/logout", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json() == {"mensaje": "Sesión cerrada correctamente."}
    filas = tokens_de(flask_app, EMAIL)
    assert len(filas) == 1
    assert filas[0][1] is True


@pytest.mark.parametrize(
    "metodo,ruta",
    [("put", "/api/auth/me"), ("post", "/api/auth/me"), ("delete", "/api/auth/logout"), ("put", "/api/auth/login")],
)
def test_otros_metodos_405(client, api_auth, metodo, ruta):
    """Métodos no definidos responden 405 en JSON."""
    headers = api_auth("Sector Comedor")
    assert_error(getattr(client, metodo)(ruta, headers=headers), 405)


# ---------------------------------------------------------------------------
# Logs
# ---------------------------------------------------------------------------


def test_los_logs_no_incluyen_secretos(flask_app, client, make_user, caplog):
    """Se registran eventos de auth, pero nunca tokens ni contraseñas."""
    caplog.set_level(logging.INFO, logger=flask_app.logger.name)
    make_user("Sector Comedor", email=EMAIL)
    token = obtener_token(client, EMAIL)
    client.get("/api/auth/me", headers=bearer(token))
    client.post("/api/auth/logout", headers=bearer(token))
    login_api(client, EMAIL, "clave-mala-123")

    assert caplog.records, "El 11.3 pide registrar login y logout con current_app.logger"
    assert token not in caplog.text
    assert PASSWORD not in caplog.text
    assert "clave-mala-123" not in caplog.text