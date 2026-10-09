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


def test_login_form_renders_validation_constraints_and_blue_button():
    response = make_app().test_client().get("/auth/login")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'action="/auth/login"' in html
    assert 'method="post"' in html
    assert "novalidate" in html
    assert "bg-blue-600" in html
    assert 'name="csrf_token"' in html
    assert 'type="email"' in html
    assert 'name="email"' in html
    assert 'name="password"' in html
    assert 'maxlength="120"' in html
    assert 'maxlength="128"' in html
    assert "required" in html
    assert 'class="w-full text-white bg-blue-600' in html
    assert ">GH</span>" in html
    assert "Gestión Hospitalaria" in html


def test_login_form_shows_all_server_validation_errors_together():
    response = make_app(csrf_enabled=False).test_client().post(
        "/auth/login",
        data={"email": "no-es-un-email", "password": ""},
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "El campo debe ser un correo electrónico" in html
    assert "Este campo es obligatorio" in html
    assert html.count("text-sm text-red-600") == 2
