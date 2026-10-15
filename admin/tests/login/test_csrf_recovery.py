"""Recuperación del inicio de sesión ante una sesión CSRF perdida."""
import re

from tests.constantes import ADMIN_EMAIL, ADMIN_PASSWORD


def _token_csrf(response):
    coincidencia = re.search(
        rb'<input[^>]+name="csrf_token"[^>]+value="([^"]+)"',
        response.data,
    )
    assert coincidencia is not None
    return coincidencia.group(1).decode()


def test_login_recupera_sesion_csrf_perdida_sin_desactivar_proteccion(
    flask_app, client
):
    flask_app.config["WTF_CSRF_ENABLED"] = True
    formulario_viejo = client.get("/auth/login")
    token_viejo = _token_csrf(formulario_viejo)

    client.delete_cookie(flask_app.config["SESSION_COOKIE_NAME"])
    respuesta_sin_sesion = client.post(
        "/auth/login",
        data={
            "csrf_token": token_viejo,
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD,
        },
    )

    assert respuesta_sin_sesion.status_code == 302
    assert respuesta_sin_sesion.headers["Location"].endswith("/auth/login")
    formulario_nuevo = client.get("/auth/login")
    assert "La sesión del formulario expiró" in formulario_nuevo.get_data(
        as_text=True
    )
    token_nuevo = _token_csrf(formulario_nuevo)

    login = client.post(
        "/auth/login",
        data={
            "csrf_token": token_nuevo,
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD,
        },
    )

    assert login.status_code == 302
    assert login.headers["Location"].endswith("/")
    assert client.get("/").status_code == 200
