"""Verifica el renderizado del formulario de login y sus validaciones."""

from pathlib import Path

from flask import Flask
from app.controllers.auth.login import login_bp


def make_app(csrf_enabled=True):
    template_folder = Path(__file__).resolve().parents[2] / "src" / "web" / "templates"
    app = Flask(__name__, template_folder=str(template_folder))
    app.config.update(
        SECRET_KEY="test-secret",
        WTF_CSRF_ENABLED=csrf_enabled,
    )
    app.register_blueprint(login_bp)
    return app


def test_login_form_renders_client_side_validation():
    response = make_app().test_client().get("/auth/login")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'action="/auth/login"' in html
    assert 'method="post"' in html
    assert 'name="csrf_token"' in html
    assert 'type="email"' in html
    assert 'name="email"' in html
    assert 'name="password"' in html
    assert 'minlength="6"' in html
    assert 'maxlength="120"' in html
    assert "required" in html


def test_login_form_keeps_server_side_validation():
    response = make_app(csrf_enabled=False).test_client().post(
        "/auth/login",
        data={"email": "no-es-un-email", "password": "123"},
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert html.count('role="alert"') == 2
