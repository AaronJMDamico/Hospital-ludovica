"""Alta y edición de sectores mediante las rutas web."""
import re

import pytest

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


def test_formulario_nuevo_requiere_sesion_de_administrador(
    flask_app, client, make_user
):
    response = client.get("/sectores/nuevo")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/login")
    jefe_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        admin_id = _admin_id()
    _login_as(client, admin_id)

    response = client.get("/sectores/nuevo")

    assert response.status_code == 200
    assert b'id="sector-name"' in response.data
    assert b'name="jefes"' in response.data
    assert b"Usa Espacio o Enter para alternar la selecci" in response.data
    assert b'event.key === "Enter"' in response.data


def test_crear_sector_y_asignar_varios_jefes(flask_app, client, make_user):
    jefe_uno = make_user("Jefe de Servicio")
    jefe_dos = make_user("Jefe de Servicio")
    with flask_app.app_context():
        admin_id = _admin_id()
    _login_as(client, admin_id)
    token = _csrf_token(client, "/sectores/nuevo")

    response = client.post(
        "/sectores/nuevo",
        data={
            "csrf_token": token,
            "nombre": "  Neonatología ",
            "descripcion": " Atención especializada ",
            "activo": "true",
            "jefes": [str(jefe_uno), str(jefe_dos)],
        },
    )

    assert response.status_code == 302
    with flask_app.app_context():
        sector = Sector.query.filter_by(nombre="Neonatología").one()
        assert sector.descripcion == "Atención especializada"
        assert sector.activo is True
        assert sector.fecha_creacion is not None
        assert db.session.get(User, jefe_uno).sector_id == sector.id
        assert db.session.get(User, jefe_dos).sector_id == sector.id


def test_no_crea_sector_con_nombre_vacio_o_duplicado(
    flask_app, client, make_user
):
    with flask_app.app_context():
        db.session.add(Sector(nombre="Sector Existente"))
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)
    datos = {
        "csrf_token": _csrf_token(client, "/sectores/nuevo"),
        "descripcion": "",
        "activo": "true",
    }

    vacio = client.post("/sectores/nuevo", data={**datos, "nombre": " "})
    duplicado = client.post(
        "/sectores/nuevo", data={**datos, "nombre": " sector existente "}
    )

    assert vacio.status_code == 400
    assert b"El nombre del sector es obligatorio" in vacio.data
    assert duplicado.status_code == 400
    assert b"Ya existe un sector con ese nombre" in duplicado.data
    with flask_app.app_context():
        assert Sector.query.filter_by(nombre="Sector Existente").count() == 1


def test_crear_sector_rechaza_usuario_que_no_es_jefe(
    flask_app, client, make_user
):
    otro_usuario = make_user("Sector Comedor")
    with flask_app.app_context():
        admin_id = _admin_id()
    _login_as(client, admin_id)
    token = _csrf_token(client, "/sectores/nuevo")

    response = client.post(
        "/sectores/nuevo",
        data={
            "csrf_token": token,
            "nombre": "Sector Prueba",
            "activo": "true",
            "jefes": [str(otro_usuario)],
        },
    )

    assert response.status_code == 400
    assert b"no tiene el rol Jefe de Servicio" in response.data
    with flask_app.app_context():
        assert Sector.query.filter_by(nombre="Sector Prueba").first() is None


def test_crear_sector_inactivo_no_acepta_asignaciones(
    flask_app, client, make_user
):
    jefe_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        admin_id = _admin_id()
    _login_as(client, admin_id)
    token = _csrf_token(client, "/sectores/nuevo")

    response = client.post(
        "/sectores/nuevo",
        data={
            "csrf_token": token,
            "nombre": "Sector Inactivo",
            "activo": "false",
            "jefes": [str(jefe_id)],
        },
    )

    assert response.status_code == 400
    assert b"No se pueden asignar jefes a un sector inactivo" in response.data
    with flask_app.app_context():
        assert Sector.query.filter_by(nombre="Sector Inactivo").first() is None


def test_editar_sector_actualiza_datos_y_reasigna_jefes(
    flask_app, client, make_user
):
    jefe_anterior = make_user("Jefe de Servicio")
    jefe_nuevo = make_user("Jefe de Servicio")
    with flask_app.app_context():
        sector = Sector(nombre="Sector Original")
        db.session.add(sector)
        db.session.commit()
        sector_id = sector.id
        db.session.get(User, jefe_anterior).sector_id = sector_id
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)
    token = _csrf_token(client, f"/sectores/{sector_id}/editar")

    response = client.post(
        f"/sectores/{sector_id}/editar",
        data={
            "csrf_token": token,
            "nombre": "Sector Actualizado",
            "descripcion": "Nueva descripción",
            "activo": "true",
            "jefes": [str(jefe_nuevo)],
        },
    )

    assert response.status_code == 302
    with flask_app.app_context():
        sector = db.session.get(Sector, sector_id)
        assert sector.nombre == "Sector Actualizado"
        assert sector.descripcion == "Nueva descripción"
        assert db.session.get(User, jefe_anterior).sector_id is None
        assert db.session.get(User, jefe_nuevo).sector_id == sector_id


def test_no_desactiva_sector_con_usuarios_activos_asignados(
    flask_app, client, make_user
):
    jefe_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        sector = Sector(nombre="Sector con usuario activo")
        db.session.add(sector)
        db.session.commit()
        sector_id = sector.id
        db.session.get(User, jefe_id).sector_id = sector_id
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)
    token = _csrf_token(client, f"/sectores/{sector_id}/editar")

    response = client.post(
        f"/sectores/{sector_id}/editar",
        data={
            "csrf_token": token,
            "nombre": "Sector con usuario activo",
            "descripcion": "",
            "activo": "false",
        },
    )

    assert response.status_code == 400
    assert b"No se puede desactivar un sector con usuarios activos asignados" in response.data
    with flask_app.app_context():
        assert db.session.get(Sector, sector_id).activo is True
        assert db.session.get(User, jefe_id).sector_id == sector_id


def test_edicion_rechaza_jefe_asignado_a_otro_sector(
    flask_app, client, make_user
):
    jefe_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        sector_uno = Sector(nombre="Sector Uno")
        sector_dos = Sector(nombre="Sector Dos")
        db.session.add_all([sector_uno, sector_dos])
        db.session.commit()
        db.session.get(User, jefe_id).sector_id = sector_uno.id
        db.session.commit()
        admin_id = _admin_id()
        sector_dos_id = sector_dos.id
    _login_as(client, admin_id)
    token = _csrf_token(client, f"/sectores/{sector_dos_id}/editar")

    response = client.post(
        f"/sectores/{sector_dos_id}/editar",
        data={
            "csrf_token": token,
            "nombre": "Sector Dos",
            "descripcion": "",
            "activo": "true",
            "jefes": [str(jefe_id)],
        },
    )

    assert response.status_code == 400
    assert b"ya est" in response.data
    with flask_app.app_context():
        assert db.session.get(User, jefe_id).sector_id != sector_dos_id


@pytest.mark.parametrize("rol", ["Jefe de Servicio", "Sector Comedor"])
def test_solo_admin_puede_acceder_a_formularios(
    flask_app, client, make_user, rol
):
    user_id = make_user(rol)
    _login_as(client, user_id)

    assert client.get("/sectores/nuevo").status_code == 403
    assert client.get("/sectores/1/editar").status_code == 403
