"""10.4: CRUD de tipos de menú y tipos de personal (servicio y vistas)."""
import pytest

from app.database.models import (
    MenuType,
    OperationHistory,
    Staff,
    StaffType,
    User,
)
from app.extensions import db
from app.services.catalogs.management import (
    CatalogosError,
    CatalogosPermisoError,
    actualizar_tipo_menu,
    actualizar_tipo_personal,
    crear_tipo_menu,
    crear_tipo_personal,
    eliminar_tipo_menu,
    eliminar_tipo_personal,
)


def _admin(flask_app, make_user):
    with flask_app.app_context():
        return db.session.get(User, make_user("Administrador"))


def _menu_general(flask_app):
    with flask_app.app_context():
        return db.session.get(
            MenuType, MenuType.query.filter_by(nombre="General").one().id)


def _residente(flask_app):
    with flask_app.app_context():
        return db.session.get(
            StaffType, StaffType.query.filter_by(nombre="Residente").one().id)


# ---------------------------------------------------------------------------
# Servicio: tipos de menú
# ---------------------------------------------------------------------------


def test_crear_tipo_menu_y_audita(flask_app, make_user):
    admin = _admin(flask_app, make_user)
    with flask_app.app_context():
        tipo = crear_tipo_menu(admin, "Vegano")
        assert tipo.id is not None
        auditoria = OperationHistory.query.filter_by(
            entidad="tipo_menu", accion="crear").all()
        assert len(auditoria) == 1
        assert auditoria[0].detalle["nombre"] == "Vegano"


def test_menu_duplicado_y_vacio(flask_app, make_user):
    admin = _admin(flask_app, make_user)
    with flask_app.app_context():
        with pytest.raises(CatalogosError):
            crear_tipo_menu(admin, "General")
        # Único también en distintas mayúsculas ("General" ya existe).
        with pytest.raises(CatalogosError):
            crear_tipo_menu(admin, "GENERAL")
        with pytest.raises(CatalogosError):
            crear_tipo_menu(admin, "   ")


def test_editar_tipo_menu(flask_app, make_user):
    admin = _admin(flask_app, make_user)
    with flask_app.app_context():
        tipo = crear_tipo_menu(admin, "Vegano")
        actualizado = actualizar_tipo_menu(admin, tipo.id, "Crudivegano")
        assert actualizado.nombre == "Crudivegano"
        # Renombrar al nombre de otro existente se rechaza.
        with pytest.raises(CatalogosError):
            actualizar_tipo_menu(admin, tipo.id, "general")


def test_borrar_menu_sin_referencias(flask_app, make_user):
    admin = _admin(flask_app, make_user)
    with flask_app.app_context():
        tipo = crear_tipo_menu(admin, "Vegano")
        eliminar_tipo_menu(admin, tipo.id)
        assert db.session.get(MenuType, tipo.id) is None


def test_borrar_menu_referenciado_se_rechaza(flask_app, make_user):
    admin = _admin(flask_app, make_user)
    with flask_app.app_context():
        tipo = crear_tipo_menu(admin, "Vegano")
        tipo_personal = StaffType.query.filter_by(nombre="Personal Fijo").one()
        db.session.add(Staff(
            dni="30000001", nombre="Ana", apellido="Gomez",
            tipo_personal_id=tipo_personal.id, tipo_menu_id=tipo.id))
        db.session.commit()
        with pytest.raises(CatalogosError):
            eliminar_tipo_menu(admin, tipo.id)
        assert db.session.get(MenuType, tipo.id) is not None


# ---------------------------------------------------------------------------
# Servicio: tipos de personal (+ Residente inmutable)
# ---------------------------------------------------------------------------


def test_crear_y_editar_tipo_personal(flask_app, make_user):
    admin = _admin(flask_app, make_user)
    with flask_app.app_context():
        tipo = crear_tipo_personal(admin, "Pasante", False)
        assert tipo.requiere_sector is False
        actualizado = actualizar_tipo_personal(admin, tipo.id, "Pasante Rentado", True)
        assert actualizado.nombre == "Pasante Rentado"
        assert actualizado.requiere_sector is True
        with pytest.raises(CatalogosError):
            crear_tipo_personal(admin, "pasante rentado", True)


def test_residente_no_se_borra_ni_renombra(flask_app, make_user):
    admin = _admin(flask_app, make_user)
    residente = _residente(flask_app)
    with flask_app.app_context():
        with pytest.raises(CatalogosError):
            eliminar_tipo_personal(admin, residente.id)
        with pytest.raises(CatalogosError):
            actualizar_tipo_personal(
                admin, residente.id, "Residente Junior", False)
        # Sigue intacto.
        intacto = db.session.get(StaffType, residente.id)
        assert intacto.nombre == "Residente"


def test_borrar_tipo_personal_referenciado_se_rechaza(flask_app, make_user):
    admin = _admin(flask_app, make_user)
    with flask_app.app_context():
        tipo = crear_tipo_personal(admin, "Pasante", False)
        menu = MenuType.query.filter_by(nombre="General").one()
        db.session.add(Staff(
            dni="30000002", nombre="Luis", apellido="Diaz",
            tipo_personal_id=tipo.id, tipo_menu_id=menu.id))
        db.session.commit()
        with pytest.raises(CatalogosError):
            eliminar_tipo_personal(admin, tipo.id)


def test_sin_permiso_no_modifica(flask_app, make_user):
    with flask_app.app_context():
        jefe = db.session.get(User, make_user("Jefe de Servicio"))
    with flask_app.app_context():
        with pytest.raises(CatalogosPermisoError):
            crear_tipo_menu(jefe, "Vegano")
        with pytest.raises(CatalogosPermisoError):
            crear_tipo_personal(jefe, "Pasante", False)


# ---------------------------------------------------------------------------
# Vistas
# ---------------------------------------------------------------------------


def _login_admin(client, make_user, login, email_de):
    resp = login(email_de(make_user("Administrador")))
    assert resp.status_code in (200, 302)


def test_vistas_menu(flask_app, client, make_user, login, email_de):
    _login_admin(client, make_user, login, email_de)
    assert client.get("/tipos-menu/").status_code == 200
    assert "General" in client.get("/tipos-menu/").get_data(as_text=True)

    resp = client.post("/tipos-menu/nuevo", data={"nombre": "Vegano"})
    assert resp.status_code == 302
    with flask_app.app_context():
        assert MenuType.query.filter_by(nombre="Vegano").one_or_none() is not None

    # Duplicado: re-render 200 sin crear otro.
    resp = client.post("/tipos-menu/nuevo", data={"nombre": "vegano"})
    assert resp.status_code == 200
    with flask_app.app_context():
        assert MenuType.query.filter_by(nombre="Vegano").count() == 1

    with flask_app.app_context():
        tipo_id = MenuType.query.filter_by(nombre="Vegano").one().id
    resp = client.post(f"/tipos-menu/{tipo_id}/editar", data={"nombre": "Crudivegano"})
    assert resp.status_code == 302
    with flask_app.app_context():
        assert db.session.get(MenuType, tipo_id).nombre == "Crudivegano"

    # Borrar por GET nunca está permitido.
    assert client.get(f"/tipos-menu/{tipo_id}/eliminar").status_code == 405
    resp = client.post(f"/tipos-menu/{tipo_id}/eliminar")
    assert resp.status_code == 302
    with flask_app.app_context():
        assert db.session.get(MenuType, tipo_id) is None


def test_vistas_menu_referenciado_no_se_borra(flask_app, client, make_user, login, email_de):
    _login_admin(client, make_user, login, email_de)
    with flask_app.app_context():
        menu = MenuType.query.filter_by(nombre="General").one()
        menu_id = menu.id
        tipo_personal = StaffType.query.filter_by(nombre="Personal Fijo").one()
        db.session.add(Staff(
            dni="30000003", nombre="Ana", apellido="Gomez",
            tipo_personal_id=tipo_personal.id, tipo_menu_id=menu.id))
        db.session.commit()
    resp = client.post(f"/tipos-menu/{menu_id}/eliminar")
    assert resp.status_code == 302
    with flask_app.app_context():
        assert db.session.get(MenuType, menu_id) is not None


def test_vistas_personal_y_residente(flask_app, client, make_user, login, email_de):
    _login_admin(client, make_user, login, email_de)
    html = client.get("/tipos-personal/").get_data(as_text=True)
    assert "Residente" in html
    # Residente protegido: sin botones de edición ni borrado.
    assert "Protegido" in html

    resp = client.post("/tipos-personal/nuevo",
                       data={"nombre": "Pasante"})
    assert resp.status_code == 302
    with flask_app.app_context():
        pasante = StaffType.query.filter_by(nombre="Pasante").one()
        assert pasante.requiere_sector is False
        residente_id = StaffType.query.filter_by(nombre="Residente").one().id

    # Renombrar Residente por HTTP se rechaza (re-render 200, como en
    # ajustes) y no cambia nada.
    resp = client.post(f"/tipos-personal/{residente_id}/editar",
                       data={"nombre": "Residente Junior"})
    assert resp.status_code == 200
    with flask_app.app_context():
        assert db.session.get(StaffType, residente_id).nombre == "Residente"

    resp = client.post(f"/tipos-personal/{residente_id}/eliminar")
    assert resp.status_code == 302
    with flask_app.app_context():
        assert db.session.get(StaffType, residente_id) is not None

    # Borrado normal por POST funciona.
    resp = client.post(f"/tipos-personal/{pasante.id}/eliminar")
    assert resp.status_code == 302
    with flask_app.app_context():
        assert db.session.get(StaffType, pasante.id) is None


def test_jefe_sin_permiso_recibe_403(flask_app, client, make_user, login, email_de):
    resp = login(email_de(make_user("Jefe de Servicio")))
    assert resp.status_code in (200, 302)
    # Tiene lectura pero no escritura.
    assert client.get("/tipos-menu/").status_code == 200
    assert client.get("/tipos-personal/").status_code == 200
    assert client.post("/tipos-menu/nuevo", data={"nombre": "Vegano"}).status_code == 403
    assert client.post("/tipos-personal/nuevo", data={"nombre": "Pasante"}).status_code == 403
    with flask_app.app_context():
        general_id = MenuType.query.filter_by(nombre="General").one().id
        residente_id = StaffType.query.filter_by(nombre="Residente").one().id
    assert client.post(
        f"/tipos-menu/{general_id}/editar", data={"nombre": "X"}).status_code == 403
    assert client.post(
        f"/tipos-menu/{general_id}/eliminar").status_code == 403
    assert client.post(
        f"/tipos-personal/{residente_id}/eliminar").status_code == 403
