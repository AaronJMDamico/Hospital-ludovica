"""10.3: pantalla de ajustes en /configuracion/ (ver y editar)."""
from app.database.models import Configuration, OperationHistory
from app.extensions import db


def _login_admin(client, make_user, login, email_de):
    """Loguea un Administrador; falla fuerte si el login no se concreta."""
    resp = login(email_de(make_user("Administrador")))
    assert resp.status_code in (200, 302)
    return resp


def _ajustes(flask_app):
    with flask_app.app_context():
        return db.session.get(Configuration, Configuration.obtener().id)


def test_admin_ve_el_formulario(flask_app, client, make_user, login, email_de):
    _login_admin(client, make_user, login, email_de)
    resp = client.get("/configuracion/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Guardar cambios" in html
    assert 'name="items_por_pagina"' in html
    assert 'name="mensaje_mantenimiento"' in html


def test_admin_guarda_cambios_y_audita(flask_app, client, make_user, login, email_de):
    _login_admin(client, make_user, login, email_de)
    resp = client.post("/configuracion/", data={
        "items_por_pagina": "10",
        "sitio_en_mantenimiento": "y",
        "mensaje_mantenimiento": "Mantenimiento programado",
    })
    assert resp.status_code == 302  # POST-redirect-GET
    config = _ajustes(flask_app)
    assert config.items_por_pagina == 10
    assert config.sitio_en_mantenimiento is True
    assert config.mensaje_mantenimiento == "Mantenimiento programado"
    with flask_app.app_context():
        auditoria = OperationHistory.query.filter_by(
            entidad="configuracion", accion="actualizar").all()
        assert len(auditoria) == 1
        assert auditoria[0].detalle["items_por_pagina"]["nuevo"] == 10


def test_valor_invalido_no_guarda(flask_app, client, make_user, login, email_de):
    _login_admin(client, make_user, login, email_de)
    resp = client.post("/configuracion/", data={
        "items_por_pagina": "500",
        "mensaje_mantenimiento": "Mantenimiento programado",
    })
    assert resp.status_code == 200  # re-render con errores, sin redirect
    assert _ajustes(flask_app).items_por_pagina == 25


def test_checkbox_ausente_apaga_mantenimiento(flask_app, client, make_user, login, email_de):
    _login_admin(client, make_user, login, email_de)
    client.post("/configuracion/", data={
        "items_por_pagina": "25",
        "sitio_en_mantenimiento": "y",
        "mensaje_mantenimiento": "Mantenimiento programado",
    })
    assert _ajustes(flask_app).sitio_en_mantenimiento is True
    # Sin el campo del checkbox: WTForms lo interpreta como False.
    resp = client.post("/configuracion/", data={
        "items_por_pagina": "25",
        "mensaje_mantenimiento": "Mantenimiento programado",
    })
    assert resp.status_code == 302
    assert _ajustes(flask_app).sitio_en_mantenimiento is False


def test_jefe_no_entra_ni_publica(flask_app, client, make_user, login, email_de):
    resp = login(email_de(make_user("Jefe de Servicio")))
    assert resp.status_code in (200, 302)
    assert client.get("/configuracion/").status_code == 403
    assert client.post("/configuracion/", data={
        "items_por_pagina": "10",
        "mensaje_mantenimiento": "Mantenimiento programado",
    }).status_code == 403
    assert _ajustes(flask_app).items_por_pagina == 25


def test_admin_apaga_mantenimiento_con_mantenimiento_activo(
    flask_app, client, make_user, login, email_de
):
    _login_admin(client, make_user, login, email_de)
    client.post("/configuracion/", data={
        "items_por_pagina": "25",
        "sitio_en_mantenimiento": "y",
        "mensaje_mantenimiento": "Volvemos pronto",
    })
    # El admin pasa el modo mantenimiento por tener configuracion_update.
    assert client.get("/configuracion/").status_code == 200
    resp = client.post("/configuracion/", data={
        "items_por_pagina": "25",
        "mensaje_mantenimiento": "Volvemos pronto",
    })
    assert resp.status_code == 302
    assert _ajustes(flask_app).sitio_en_mantenimiento is False
