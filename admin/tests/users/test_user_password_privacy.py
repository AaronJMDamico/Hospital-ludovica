import logging

from app.database.models import Role, User
from app.extensions import db
from tests.constantes import ADMIN_EMAIL


def _authenticate_admin(flask_app, client):
    flask_app.config["WTF_CSRF_ENABLED"] = False
    with flask_app.app_context():
        admin_id = User.find_by_email(ADMIN_EMAIL).id
    with client.session_transaction() as session:
        session["user_id"] = admin_id


def test_passwords_and_hashes_never_appear_in_user_responses_or_logs(
    flask_app, client, caplog
):
    flask_app.config["WTF_CSRF_ENABLED"] = False
    _authenticate_admin(flask_app, client)
    caplog.set_level(logging.DEBUG)

    create_password = "Create-Secret-483!"
    with flask_app.app_context():
        role_id = Role.query.filter_by(nombre="Sector Comedor").one().id
    create_response = client.post(
        "/usuarios/nuevo",
        data={
            "email": "privacy-create@test.com",
            "nombre": "Privacy",
            "apellido": "Create",
            "dni": "88771234",
            "rol_id": str(role_id),
            "sector_id": "0",
            "activo": "1",
            "password": create_password,
            "confirm_password": create_password,
        },
    )
    assert create_response.status_code == 302

    with flask_app.app_context():
        created_user = User.find_by_email("privacy-create@test.com")
        user_id = created_user.id
        stored_hash = created_user.password_hash

    update_password = "Update-Secret-572!"
    update_response = client.post(
        f"/usuarios/editar/{user_id}",
        data={
            "email": "privacy-create@test.com",
            "nombre": "Privacy",
            "apellido": "Updated",
            "dni": "88771234",
            "rol_id": str(role_id),
            "sector_id": "0",
            "activo": "1",
            "password": update_password,
            "confirm_password": update_password,
        },
    )
    assert update_response.status_code == 302

    response_bodies = [
        create_response.get_data(as_text=True),
        update_response.get_data(as_text=True),
        client.get(f"/usuarios/{user_id}").get_data(as_text=True),
        client.get(f"/usuarios/editar/{user_id}").get_data(as_text=True),
        client.get("/usuarios/").get_data(as_text=True),
    ]

    client.post("/auth/logout")
    failed_login_password = "Login-Secret-394!"
    login_response = client.post(
        "/auth/login",
        data={
            "email": "privacy-create@test.com",
            "password": failed_login_password,
        },
    )
    assert login_response.status_code == 401
    response_bodies.append(login_response.get_data(as_text=True))

    all_output = "\n".join(response_bodies + [caplog.text])
    for secret in (create_password, update_password, failed_login_password, stored_hash):
        assert secret not in all_output
    assert "password_hash" not in all_output
