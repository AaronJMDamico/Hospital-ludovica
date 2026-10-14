"""Bloqueo de usuarios y asignación de roles."""
import pytest

from app.database.models import Role, Sector, User
from app.extensions import db
from app.services.users import management
from app.services.users.management import ReglaError
from tests.constantes import ADMIN_EMAIL, ADMIN_PASSWORD


def _usuario(flask_app, uid):
    return db.session.get(User, uid)


def test_usuario_bloqueado_no_puede_loguearse(client, make_user, login, email_de):
    uid = make_user("Sector Comedor", activo=False)
    resp = login(email_de(uid))
    assert resp.status_code == 403
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_bloqueo_corta_sesion_abierta(flask_app, client, make_user, login, email_de):
    uid = make_user("Servicio de Alimentacion")
    login(email_de(uid))
    assert client.get("/admin/personal/").status_code == 200
    with flask_app.app_context():
        _usuario(flask_app, uid).activo = False
        db.session.commit()
    assert client.get("/admin/personal/").status_code in (401, 302)


def test_servicio_no_bloquea_administrador(flask_app, make_user):
    uid = make_user("Administrador")
    with flask_app.app_context():
        with pytest.raises(ReglaError):
            user_admin.bloquear(_usuario(flask_app, uid))
        assert _usuario(flask_app, uid).activo is True


def test_servicio_bloquea_y_desbloquea(flask_app, make_user):
    uid = make_user("Jefe de Servicio")
    with flask_app.app_context():
        user = _usuario(flask_app, uid)
        user_admin.bloquear(user)
        assert user.activo is False
        user_admin.desbloquear(user)
        assert user.activo is True


def test_http_admin_bloquea_usuario(flask_app, client, make_user, login):
    objetivo = make_user("Sector Comedor")
    login(ADMIN_EMAIL, ADMIN_PASSWORD)
    resp = client.post(f"/usuarios/{objetivo}/bloqueo", data={"accion": "bloquear"})
    assert resp.status_code == 302
    with flask_app.app_context():
        assert _usuario(flask_app, objetivo).activo is False


def test_http_admin_no_puede_bloquear_a_otro_admin(flask_app, client, make_user, login):
    otro_admin = make_user("Administrador")
    login(ADMIN_EMAIL, ADMIN_PASSWORD)
    client.post(f"/usuarios/{otro_admin}/bloqueo", data={"accion": "bloquear"})
    with flask_app.app_context():
        assert _usuario(flask_app, otro_admin).activo is True


@pytest.mark.parametrize("rol", ["Jefe de Servicio", "Servicio de Alimentacion", "Sector Comedor"])
def test_http_no_admin_recibe_403(client, make_user, login, email_de, rol):
    objetivo = make_user("Sector Comedor")
    login(email_de(make_user(rol)))
    assert client.post(f"/usuarios/{objetivo}/bloqueo", data={"accion": "bloquear"}).status_code == 403
    assert client.post(f"/usuarios/{objetivo}/rol", data={"rol_id": 1}).status_code == 403


def test_jefe_requiere_sector(flask_app, make_user):
    uid = make_user("Sector Comedor")
    with flask_app.app_context():
        jefe = Role.query.filter_by(nombre="Jefe de Servicio").one()
        with pytest.raises(ReglaError):
            user_admin.asignar_rol(_usuario(flask_app, uid), jefe.id, None)


def test_jefe_no_acepta_sector_inactivo(flask_app, make_user):
    uid = make_user("Sector Comedor")
    with flask_app.app_context():
        sector = Sector(nombre="Sector inactivo de test", activo=False)
        db.session.add(sector)
        db.session.commit()
        jefe = Role.query.filter_by(nombre="Jefe de Servicio").one()
        with pytest.raises(ReglaError):
            user_admin.asignar_rol(_usuario(flask_app, uid), jefe.id, sector.id)


def test_cambiar_de_jefe_a_otro_rol_borra_sector(flask_app, make_user):
    with flask_app.app_context():
        sector = Sector.query.filter_by(activo=True).first()
        sector_id = sector.id
    uid = make_user("Jefe de Servicio", sector_id=sector_id)
    with flask_app.app_context():
        comedor = Role.query.filter_by(nombre="Sector Comedor").one()
        user = _usuario(flask_app, uid)
        user_admin.asignar_rol(user, comedor.id)
        assert user.sector_id is None


def test_no_se_quita_rol_al_ultimo_admin(flask_app):
    with flask_app.app_context():
        admin = User.find_by_email(ADMIN_EMAIL)
        comedor = Role.query.filter_by(nombre="Sector Comedor").one()
        with pytest.raises(ReglaError):
            user_admin.asignar_rol(admin, comedor.id)