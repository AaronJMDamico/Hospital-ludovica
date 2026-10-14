import pytest
from wtforms.validators import Regexp
from wtforms.validators import ValidationError

from app.database.models import Role, Sector
from app.forms.user.choices import load_choices
from app.forms.user.create import UserCreateForm
from app.forms.user.update import UserUpdateForm


def test_input_macro_renders_field_validation_errors(flask_app):
    with flask_app.test_request_context():
        form = UserCreateForm()
        form.nombre.errors = ["El nombre ingresado no es válido."]
        html = flask_app.jinja_env.get_template("macros/input.html").module.render_field(
            form.nombre
        )

    assert "El nombre ingresado no es válido." in html
    assert "class=\"text-sm text-red-600" in html


@pytest.mark.parametrize("form_class", [UserCreateForm, UserUpdateForm])
@pytest.mark.parametrize("field_name", ["nombre", "apellido"])
def test_name_fields_validate_format_and_render_browser_constraints(
    flask_app, form_class, field_name
):
    with flask_app.test_request_context():
        form = form_class()
        field = form[field_name]
        validator = next(v for v in field.validators if isinstance(v, Regexp))

        field.data = "María-José O'Connor"
        validator(form, field)

        field.data = "Nombre123"
        with pytest.raises(ValidationError):
            validator(form, field)

        assert field.render_kw["minlength"] == 2
        assert field.render_kw["maxlength"] == 80
        assert "pattern" in field.render_kw


@pytest.mark.parametrize("form_class", [UserCreateForm, UserUpdateForm])
def test_password_fields_render_length_constraints(flask_app, form_class):
    with flask_app.test_request_context():
        form = form_class()

    assert form.password.render_kw["minlength"] == 8
    assert form.password.render_kw["maxlength"] == 128
    assert form.confirm_password.render_kw["maxlength"] == 128


def test_confirmacion_de_contrasena_vacia_muestra_error_en_espanol(flask_app):
    with flask_app.test_request_context():
        form = UserCreateForm()
        validator = form.confirm_password.validators[0]

    assert validator.message == "Debes confirmar la contraseña."


def test_formularios_cargan_validacion_personalizada_en_espanol(
    flask_app, client, make_user
):
    admin_id = make_user("Administrador")
    usuario_id = make_user("Sector Comedor")
    with client.session_transaction() as session:
        session["user_id"] = admin_id

    alta = client.get("/usuarios/nuevo").get_data(as_text=True)
    edicion = client.get(f"/usuarios/editar/{usuario_id}").get_data(as_text=True)
    script_response = client.get("/static/js/user/user_form.js?v=2")
    assert script_response.status_code == 200
    script = script_response.get_data(as_text=True)

    for pagina in (alta, edicion):
        assert 'method="POST" novalidate' in pagina
        assert "js/user/user_form.js?v=2" in pagina
    assert "El campo debe ser un correo electrónico." in script
    assert "Selecciona un sector para el Jefe de Servicio." in script
    assert "Las contraseñas deben coincidir." in script


@pytest.mark.parametrize("form_class", [UserCreateForm, UserUpdateForm])
def test_dni_fields_limit_input_to_ten_digits(flask_app, form_class):
    with flask_app.test_request_context():
        form = form_class()

    assert form.dni.render_kw["maxlength"] == 10
    assert form.dni.render_kw["inputmode"] == "numeric"
    assert form.dni.render_kw["pattern"] == "[0-9]{7,10}"


@pytest.mark.parametrize("form_class", [UserCreateForm, UserUpdateForm])
def test_sector_es_requerido_solo_para_jefe_de_servicio(flask_app, form_class):
    with flask_app.app_context(), flask_app.test_request_context():
        form = form_class()
        load_choices(form)
        rol_jefe = Role.query.filter_by(nombre="Jefe de Servicio").one()
        rol_comedor = Role.query.filter_by(nombre="Sector Comedor").one()
        sector = Sector.query.filter_by(activo=True).first()
        validar_sector = form.sector_id.validators[0]

        form.rol_id.data = rol_comedor.id
        form.sector_id.data = 0
        assert validar_sector(form, form.sector_id) is None

        form.rol_id.data = rol_jefe.id
        form.sector_id.data = 0
        with pytest.raises(ValidationError, match="Debe seleccionar un sector"):
            validar_sector(form, form.sector_id)

        form.sector_id.data = sector.id
        assert validar_sector(form, form.sector_id) is None
