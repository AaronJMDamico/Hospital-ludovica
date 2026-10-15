"""10.2: modo mantenimiento y paginación según ajustes."""
from app.database.models import Sector, User
from app.extensions import db
from app.services.settings.configuration import actualizar_ajustes
from app.utils.paginations import paginate


def _ajustar(flask_app, make_user, **cambios):
    with flask_app.app_context():
        admin = db.session.get(User, make_user(
            "Administrador", email="ajustes@test.com"))
        actualizar_ajustes(admin, **cambios)


def test_mantenimiento_bloquea_a_rol_operativo(flask_app, client, make_user, login, email_de):
    _ajustar(flask_app, make_user, sitio_en_mantenimiento=True,
             mensaje_mantenimiento="Volvemos pronto")
    login(email_de(make_user("Jefe de Servicio")))
    resp = client.get("/sectores/")
    assert resp.status_code == 503
    assert "Volvemos pronto" in resp.get_data(as_text=True)


def test_mantenimiento_deja_pasar_al_administrador(flask_app, client, make_user, login, email_de):
    _ajustar(flask_app, make_user, sitio_en_mantenimiento=True)
    login(email_de(make_user("Administrador")))
    assert client.get("/sectores/").status_code == 200


def test_mantenimiento_deja_abierto_el_login(flask_app, client, make_user):
    _ajustar(flask_app, make_user, sitio_en_mantenimiento=True)
    assert client.get("/auth/login").status_code == 200


def test_sin_mantenimiento_todo_normal(client, make_user, login, email_de):
    login(email_de(make_user("Administrador")))
    assert client.get("/sectores/").status_code == 200


def test_mantenimiento_ofrece_salida_segun_sesion(
    flask_app, client, make_user, login, email_de
):
    _ajustar(flask_app, make_user, sitio_en_mantenimiento=True)
    # Anónimo: link al login.
    html = client.get("/sectores/").get_data(as_text=True)
    assert 'href="/auth/login"' in html
    # Logueado sin permiso: form de logout (el login lo devolvería al 503).
    login(email_de(make_user("Jefe de Servicio")))
    html = client.get("/sectores/").get_data(as_text=True)
    assert 'action="/auth/logout"' in html
    assert 'href="/auth/login"' not in html


def test_paginate_respeta_items_por_pagina(flask_app, make_user):
    _ajustar(flask_app, make_user, items_por_pagina=1)
    with flask_app.test_request_context("/?page=2"):
        pagina = paginate(db.select(Sector).order_by(Sector.nombre))
        assert len(pagina.items) == 1
        assert pagina.page == 2
        assert pagina.pages == Sector.query.count()
