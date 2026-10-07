"""11.2 y 11.3 · Token Bearer y endpoints de autenticación de la API."""
import pytest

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
    texto = login_api(client, EMAIL).get_data(as_text=True).lower()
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