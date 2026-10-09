import pytest
from wtforms.validators import Regexp
from wtforms.validators import ValidationError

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


@pytest.mark.parametrize("form_class", [UserCreateForm, UserUpdateForm])
def test_dni_fields_limit_input_to_ten_digits(flask_app, form_class):
    with flask_app.test_request_context():
        form = form_class()

    assert form.dni.render_kw["maxlength"] == 10
    assert form.dni.render_kw["inputmode"] == "numeric"
    assert form.dni.render_kw["pattern"] == "[0-9]{7,10}"
