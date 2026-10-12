from app.database.models import User
from app.extensions import db
from tests.constantes import ADMIN_EMAIL


def _authenticate(flask_app, client, user_id):
    flask_app.config["WTF_CSRF_ENABLED"] = False
    with client.session_transaction() as session:
        session["user_id"] = user_id


def test_admin_can_view_user_details_without_exposing_password(
    flask_app, client, make_user
):
    user_id = make_user("Sector Comedor")
    with flask_app.app_context():
        admin_id = User.find_by_email(ADMIN_EMAIL).id
        user = db.session.get(User, user_id)
        password_hash = user.password_hash
    _authenticate(flask_app, client, admin_id)

    response = client.get(f"/usuarios/{user_id}")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Detalle del usuario" in html
    assert user.email in html
    assert user.nombre in html
    assert user.apellido in html
    assert "Sector Comedor" in html
    assert "Editar datos" in html
    assert password_hash not in html
    assert "password_hash" not in html


def test_user_list_links_to_detail(flask_app, client, make_user):
    user_id = make_user("Sector Comedor")
    with flask_app.app_context():
        admin_id = User.find_by_email(ADMIN_EMAIL).id
    _authenticate(flask_app, client, admin_id)

    response = client.get("/usuarios/")

    assert response.status_code == 200
    assert f'href="/usuarios/{user_id}"' in response.get_data(as_text=True)


def test_user_without_show_permission_cannot_view_user(
    flask_app, client, make_user
):
    user_id = make_user("Sector Comedor")
    other_user_id = make_user("Servicio de Alimentacion")
    _authenticate(flask_app, client, other_user_id)

    response = client.get(f"/usuarios/{user_id}")

    assert response.status_code == 403


def test_show_returns_not_found_for_unknown_user(flask_app, client):
    with flask_app.app_context():
        admin_id = User.find_by_email(ADMIN_EMAIL).id
    _authenticate(flask_app, client, admin_id)

    response = client.get("/usuarios/999999")

    assert response.status_code == 404
