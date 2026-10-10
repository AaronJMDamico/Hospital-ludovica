from app.database.models import Role, Sector, User
from app.extensions import db
from tests.constantes import ADMIN_EMAIL


def _authenticate_admin(flask_app, client):
    flask_app.config["WTF_CSRF_ENABLED"] = False
    with flask_app.app_context():
        admin_id = User.find_by_email(ADMIN_EMAIL).id
    with client.session_transaction() as session:
        session["user_id"] = admin_id


def test_create_user_can_start_inactive(flask_app, client):
    _authenticate_admin(flask_app, client)
    with flask_app.app_context():
        rol_id = Role.query.filter_by(nombre="Sector Comedor").one().id

    response = client.post(
        "/usuarios/nuevo",
        data={
            "email": "inactivo@test.com",
            "nombre": "Usuario",
            "apellido": "Inactivo",
            "dni": "12345678",
            "rol_id": str(rol_id),
            "sector_id": "0",
            "activo": "0",
            "password": "Clave-de-test-123",
            "confirm_password": "Clave-de-test-123",
        },
    )

    assert response.status_code == 302
    with flask_app.app_context():
        user = User.find_by_email("inactivo@test.com")
        assert user is not None
        assert user.activo is False
        assert user.sector_id is None


def test_create_reports_duplicate_email_and_dni_together(
    flask_app, client, make_user
):
    email_user_id = make_user("Sector Comedor", email="repetido@test.com")
    dni_user_id = make_user("Sector Comedor")
    _authenticate_admin(flask_app, client)
    with flask_app.app_context():
        email_user = db.session.get(User, email_user_id)
        dni_user = db.session.get(User, dni_user_id)
        role_id = Role.query.filter_by(nombre="Sector Comedor").one().id
        duplicate_email = email_user.email
        duplicate_dni = dni_user.dni

    response = client.post(
        "/usuarios/nuevo",
        data={
            "email": duplicate_email,
            "nombre": "Usuario",
            "apellido": "Duplicado",
            "dni": duplicate_dni,
            "rol_id": str(role_id),
            "sector_id": "0",
            "activo": "1",
            "password": "Clave-de-test-123",
            "confirm_password": "Clave-de-test-123",
        },
    )

    assert response.status_code == 200
    response_text = response.get_data(as_text=True)
    assert "El email ya está registrado." in response_text
    assert "El DNI ya está registrado." in response_text


def test_create_reports_duplicate_email_dni_and_password_errors_together(
    flask_app, client, make_user
):
    email_user_id = make_user("Sector Comedor", email="repetido@test.com")
    dni_user_id = make_user("Sector Comedor")
    _authenticate_admin(flask_app, client)
    with flask_app.app_context():
        email_user = db.session.get(User, email_user_id)
        dni_user = db.session.get(User, dni_user_id)
        role_id = Role.query.filter_by(nombre="Sector Comedor").one().id
        duplicate_email = email_user.email
        duplicate_dni = dni_user.dni

    response = client.post(
        "/usuarios/nuevo",
        data={
            "email": duplicate_email,
            "nombre": "Usuario",
            "apellido": "Duplicado",
            "dni": duplicate_dni,
            "rol_id": str(role_id),
            "sector_id": "0",
            "activo": "1",
            "password": "corta",
            "confirm_password": "diferente",
        },
    )

    assert response.status_code == 200
    response_text = response.get_data(as_text=True)
    assert "El email ya está registrado." in response_text
    assert "El DNI ya está registrado." in response_text
    assert "Debe tener entre 8 y 128 caracteres" in response_text
    assert "Las contraseñas deben coincidir" in response_text


def test_create_reports_all_field_validation_errors_together(flask_app, client):
    _authenticate_admin(flask_app, client)
    with flask_app.app_context():
        role_id = Role.query.filter_by(nombre="Sector Comedor").one().id

    response = client.post(
        "/usuarios/nuevo",
        data={
            "email": "no-es-email",
            "nombre": "Usuario",
            "apellido": "Password",
            "dni": "123x",
            "rol_id": str(role_id),
            "sector_id": "0",
            "activo": "1",
            "password": "corta12",
            "confirm_password": "corta12",
        },
    )

    assert response.status_code == 200
    response_text = response.get_data(as_text=True)
    assert "El campo debe ser un correo electrónico" in response_text
    assert "Solo números (7 a 10 dígitos)" in response_text
    assert "Debe tener entre 8 y 128 caracteres" in response_text


def test_update_user_can_change_status(flask_app, client, make_user):
    user_id = make_user("Sector Comedor", activo=False)
    _authenticate_admin(flask_app, client)
    with flask_app.app_context():
        user = db.session.get(User, user_id)
        rol_id = user.rol_id
        user_data = {
            "email": user.email,
            "nombre": user.nombre,
            "apellido": user.apellido,
            "dni": user.dni,
        }

    response = client.post(
        f"/usuarios/editar/{user_id}",
        data={
            **user_data,
            "rol_id": str(rol_id),
            "sector_id": "0",
            "activo": "1",
            "password": "",
            "confirm_password": "",
        },
    )

    assert response.status_code == 302
    with flask_app.app_context():
        user = db.session.get(User, user_id)
        assert user.activo is True
        assert user.sector_id is None


def test_update_reports_duplicate_email_dni_and_password_errors_together(
    flask_app, client, make_user
):
    target_id = make_user("Sector Comedor", email="objetivo@test.com")
    email_owner_id = make_user("Sector Comedor", email="repetido@test.com")
    dni_owner_id = make_user("Sector Comedor")
    _authenticate_admin(flask_app, client)
    with flask_app.app_context():
        target = db.session.get(User, target_id)
        email_owner = db.session.get(User, email_owner_id)
        dni_owner = db.session.get(User, dni_owner_id)
        role_id = target.rol_id
        duplicate_email = email_owner.email
        duplicate_dni = dni_owner.dni

    response = client.post(
        f"/usuarios/editar/{target_id}",
        data={
            "email": duplicate_email,
            "nombre": "Usuario",
            "apellido": "Actualizado",
            "dni": duplicate_dni,
            "rol_id": str(role_id),
            "sector_id": "0",
            "activo": "1",
            "password": "corta",
            "confirm_password": "diferente",
        },
    )

    assert response.status_code == 200
    response_text = response.get_data(as_text=True)
    assert "El email ya está registrado por otro usuario." in response_text
    assert "El DNI ya está registrado por otro usuario." in response_text
    assert "Debe tener entre 8 y 128 caracteres" in response_text
    assert "Las contraseñas deben coincidir" in response_text


def test_admin_cannot_be_edited_inactive(flask_app, client):
    _authenticate_admin(flask_app, client)
    with flask_app.app_context():
        admin = User.find_by_email(ADMIN_EMAIL)
        admin_id = admin.id
        admin_role_id = admin.rol_id

    response = client.post(
        f"/usuarios/editar/{admin_id}",
        data={
            "email": ADMIN_EMAIL,
            "nombre": "Administrador",
            "apellido": "Sistema",
            "dni": "00000000",
            "rol_id": str(admin_role_id),
            "sector_id": "0",
            "activo": "0",
            "password": "",
            "confirm_password": "",
        },
    )

    assert response.status_code == 200
    assert "no pueden ser desactivados" in response.get_data(as_text=True)
    with flask_app.app_context():
        assert db.session.get(User, admin_id).activo is True


def test_update_applies_jefe_sector_rules(flask_app, client, make_user):
    user_id = make_user("Sector Comedor")
    _authenticate_admin(flask_app, client)
    with flask_app.app_context():
        user = db.session.get(User, user_id)
        user_data = {
            "email": user.email,
            "nombre": user.nombre,
            "apellido": user.apellido,
            "dni": user.dni,
        }
        jefe_id = Role.query.filter_by(nombre="Jefe de Servicio").one().id
        comedor_id = Role.query.filter_by(nombre="Sector Comedor").one().id
        sector_id = Sector.query.filter_by(activo=True).first().id

    response = client.post(
        f"/usuarios/editar/{user_id}",
        data={
            **user_data,
            "rol_id": str(jefe_id),
            "sector_id": str(sector_id),
            "activo": "1",
            "password": "",
            "confirm_password": "",
        },
    )
    assert response.status_code == 302
    with flask_app.app_context():
        user = db.session.get(User, user_id)
        assert user.rol.nombre == "Jefe de Servicio"
        assert user.sector_id == sector_id

    response = client.post(
        f"/usuarios/editar/{user_id}",
        data={
            **user_data,
            "rol_id": str(comedor_id),
            "sector_id": "0",
            "activo": "1",
            "password": "",
            "confirm_password": "",
        },
    )
    assert response.status_code == 302
    with flask_app.app_context():
        user = db.session.get(User, user_id)
        assert user.rol.nombre == "Sector Comedor"
        assert user.sector_id is None


def test_update_cannot_remove_last_active_admin(flask_app, client):
    _authenticate_admin(flask_app, client)
    with flask_app.app_context():
        admin = User.find_by_email(ADMIN_EMAIL)
        admin_id = admin.id
        comedor_id = Role.query.filter_by(nombre="Sector Comedor").one().id
        user_data = {
            "email": admin.email,
            "nombre": admin.nombre,
            "apellido": admin.apellido,
            "dni": admin.dni,
        }

    response = client.post(
        f"/usuarios/editar/{admin_id}",
        data={
            **user_data,
            "rol_id": str(comedor_id),
            "sector_id": "0",
            "activo": "1",
            "password": "",
            "confirm_password": "",
        },
    )

    assert response.status_code == 200
    assert "último Administrador" in response.get_data(as_text=True)
    with flask_app.app_context():
        admin = db.session.get(User, admin_id)
        assert admin.rol.nombre == "Administrador"
        assert admin.activo is True
