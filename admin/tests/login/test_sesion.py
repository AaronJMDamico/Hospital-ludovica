"""Login, sesión, cookie y logout."""
from datetime import timedelta

from app.database.models import User
from app.extensions import db
from tests.constantes import ADMIN_EMAIL, ADMIN_PASSWORD, PASSWORD

MSG_GENERICO = "Correo electrónico o contraseña incorrectos"


def test_ruta_protegida_sin_sesion(client):
    """Sin sesión, el admin no se puede ver (401 o redirect según tu handler)."""
    assert client.get("/usuarios/").status_code in (401, 302)


def test_login_y_static_son_publicos(client):
    assert client.get("/auth/login").status_code == 200


def test_login_correcto(client, login):
    resp = login(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert resp.status_code == 302
    assert client.get("/").status_code == 200


def test_error_generico_igual_para_clave_mala_y_email_inexistente(client, login):
    mala = login(ADMIN_EMAIL, "otra-clave")
    inexistente = login("nadie@test.com", "otra-clave")
    assert mala.status_code == inexistente.status_code == 401
    assert MSG_GENERICO in mala.get_data(as_text=True)
    assert MSG_GENERICO in inexistente.get_data(as_text=True)


def test_email_se_normaliza(client, login):
    resp = login("  ADMIN@Hospital-Ludovica.gob.ar ", ADMIN_PASSWORD)
    assert resp.status_code == 302


def test_sesion_guarda_solo_user_id_y_es_permanente(client, login):
    login(ADMIN_EMAIL, ADMIN_PASSWORD)
    with client.session_transaction() as sess:
        assert "user_id" in sess
        assert "nombre" not in sess
        assert sess.permanent is True


def test_cookie_segura_y_expiracion(flask_app, login):
    resp = login(ADMIN_EMAIL, ADMIN_PASSWORD)
    cookies = " ".join(resp.headers.getlist("Set-Cookie"))
    assert "HttpOnly" in cookies
    assert "SameSite=Lax" in cookies
    assert flask_app.config["PERMANENT_SESSION_LIFETIME"] == timedelta(minutes=30)


def test_cookie_incluye_secure_cuando_la_configuracion_lo_exige(flask_app, login):
    flask_app.config["SESSION_COOKIE_SECURE"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False

    resp = login(ADMIN_EMAIL, ADMIN_PASSWORD)

    cookies = " ".join(resp.headers.getlist("Set-Cookie"))
    assert "Secure" in cookies


def test_no_cachear(client, login):
    login(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert client.get("/").headers["Cache-Control"] == "no-store"


def test_logout_cierra_sesion(client, login):
    login(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert client.post("/auth/logout").status_code == 302
    assert client.get("/usuarios/").status_code in (401, 302)


def test_logout_solo_por_post(client, login):
    login(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert client.get("/auth/logout").status_code == 405


def test_logueado_en_login_va_al_inicio(client, login):
    login(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert client.get("/auth/login").status_code == 302


def test_user_id_inexistente_se_descarta(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 999999
    assert client.get("/usuarios/").status_code in (401, 302)
    with client.session_transaction() as sess:
        assert "user_id" not in sess