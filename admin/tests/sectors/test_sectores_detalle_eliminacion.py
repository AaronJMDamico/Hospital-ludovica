"""Detalle y eliminación protegida de sectores."""
import re

from app.database.models import Sector, User
from app.extensions import db
from tests.constantes import ADMIN_EMAIL


def _login_as(client, user_id):
    with client.session_transaction() as session:
        session["user_id"] = user_id


def _admin_id():
    return db.session.scalar(
        db.select(User.id).where(User.email == ADMIN_EMAIL)
    )


def _csrf_token(client, path):
    response = client.get(path)
    assert response.status_code == 200
    match = re.search(
        rb'<input[^>]+name="csrf_token"[^>]+value="([^"]+)"',
        response.data,
    )
    assert match is not None
    return match.group(1).decode()


def test_detalle_sector_muestra_datos_y_asociados(flask_app, client, make_user):
    jefe_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        sector = Sector(nombre="Sector Detalle", descripcion="Detalle de prueba")
        db.session.add(sector)
        db.session.commit()
        sector_id = sector.id
        db.session.get(User, jefe_id).sector_id = sector_id
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)

    response = client.get(f"/sectores/{sector_id}")

    assert response.status_code == 200
    assert b"Sector Detalle" in response.data
    assert b"Detalle de prueba" in response.data
    assert b"Jefe de Servicio" in response.data
    assert b"No se puede eliminar" in response.data


def test_detalle_sector_inexistente_responde_404(flask_app, client):
    with flask_app.app_context():
        admin_id = _admin_id()
    _login_as(client, admin_id)

    assert client.get("/sectores/999999").status_code == 404


def test_eliminar_sector_vacio(flask_app, client):
    with flask_app.app_context():
        sector = Sector(nombre="Sector Vacío para Eliminar")
        db.session.add(sector)
        db.session.commit()
        sector_id = sector.id
        admin_id = _admin_id()
    _login_as(client, admin_id)
    token = _csrf_token(client, f"/sectores/{sector_id}")

    response = client.post(
        f"/sectores/{sector_id}/eliminar",
        data={"csrf_token": token},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/sectores/")
    with flask_app.app_context():
        assert db.session.get(Sector, sector_id) is None


def test_no_eliminar_sector_asociado_y_mantener_historial(
    flask_app, client, make_user
):
    jefe_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        sector = Sector(nombre="Sector Asociado a Mantener")
        db.session.add(sector)
        db.session.commit()
        sector_id = sector.id
        db.session.get(User, jefe_id).sector_id = sector_id
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)
    token = _csrf_token(client, f"/sectores/{sector_id}")

    response = client.post(
        f"/sectores/{sector_id}/eliminar",
        data={"csrf_token": token},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "debe desactivarse en lugar de eliminarse".encode() in response.data
    with flask_app.app_context():
        sector = db.session.get(Sector, sector_id)
        assert sector is not None
        assert db.session.get(User, jefe_id).sector_id == sector_id


def test_eliminacion_sector_requiere_admin_y_csrf(
    flask_app, client, make_user
):
    flask_app.config["WTF_CSRF_ENABLED"] = True
    user_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        sector = Sector(nombre="Sector Protegido")
        db.session.add(sector)
        db.session.commit()
        sector_id = sector.id
        admin_id = _admin_id()
    _login_as(client, admin_id)
    token = _csrf_token(client, f"/sectores/{sector_id}")
    _login_as(client, user_id)

    assert client.get(f"/sectores/{sector_id}").status_code == 403
    assert client.post(
        f"/sectores/{sector_id}/eliminar",
        data={"csrf_token": token},
    ).status_code == 403

    with flask_app.app_context():
        admin_id = _admin_id()
    _login_as(client, admin_id)
    response = client.post(f"/sectores/{sector_id}/eliminar")

    assert response.status_code == 400
    with flask_app.app_context():
        assert db.session.get(Sector, sector_id) is not None
