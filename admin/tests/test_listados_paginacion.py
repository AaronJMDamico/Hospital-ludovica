"""10.2: los listados de usuarios, personal y tipos de menú respetan
``items_por_pagina``; fuera de rango se mantiene la paginación."""
from app.database.models import MenuType, Role, StaffType, User
from app.database.models.staff import Staff
from app.extensions import db
from app.services.settings.configuration import actualizar_ajustes
from tests.constantes import PASSWORD


def _ajustar(flask_app, actor, **cambios):
    with flask_app.app_context():
        actualizar_ajustes(actor, **cambios)


def _admin_actor(flask_app):
    """Crea un Administrador y lo devuelve ya cargado para usar como actor."""
    with flask_app.app_context():
        rol = Role.query.filter_by(nombre="Administrador").one()
        admin = User.create(
            email="ajustes@test.com",
            nombre="Ajustes",
            apellido="Admin",
            dni="10000000",
            password=PASSWORD,
            rol_id=rol.id,
        )
        return db.session.get(User, admin.id)


def test_usuarios_paginan_y_no_exponen_hash(flask_app, client, login, email_de):
    admin = _admin_actor(flask_app)
    with flask_app.app_context():
        rol = Role.query.filter_by(nombre="Administrador").one()
        # Apellidos elegidos para que el orden sea determinista junto al
        # admin del seed ("Sistema"): Alvarez, Sistema, Zapata.
        User.create(email="ana@test.com", nombre="Ana", apellido="Alvarez",
                    dni="10000001", password=PASSWORD, rol_id=rol.id)
        User.create(email="zoe@test.com", nombre="Zoe", apellido="Zapata",
                    dni="10000002", password=PASSWORD, rol_id=rol.id)
        hashes = [u.password_hash for u in User.query.all()]
    _ajustar(flask_app, admin, items_por_pagina=1)

    login(email_de(admin.id))
    resp = client.get("/usuarios/?page=2")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    # El segundo de la lista va en ?page=2; se calcula desde la base para
    # no acoplar el test al contenido exacto de los seeds.
    with flask_app.app_context():
        ordenados = User.query.order_by(
            User.apellido, User.nombre, User.id).all()
        esperado = ordenados[1]
        assert esperado.email in html
        for otro in [u for u in ordenados if u.id != esperado.id]:
            assert otro.email not in html
    # El hash nunca viaja al HTML, ni siquiera su nombre de columna.
    assert "password_hash" not in html
    for h in hashes:
        assert h not in html


def test_usuarios_no_superan_25_registros_aunque_ajustes_permitan_mas(
    flask_app, client, login, email_de
):
    admin = _admin_actor(flask_app)
    with flask_app.app_context():
        rol = Role.query.filter_by(nombre="Administrador").one()
        for numero in range(26):
            User.create(
                email=f"limite-{numero}@test.com",
                nombre="Usuario",
                apellido=f"Limite {numero:02}",
                dni=f"300000{numero:04}",
                password=PASSWORD,
                rol_id=rol.id,
            )
        total = User.query.count()
    _ajustar(flask_app, admin, items_por_pagina=100)

    login(email_de(admin.id))
    resp = client.get("/usuarios/")

    assert resp.status_code == 200
    assert f"Mostrando 1–25 de {total}" in resp.get_data(as_text=True)


def test_personal_pagina(flask_app, client, make_user, login, email_de):
    admin_id = make_user("Administrador")
    with flask_app.app_context():
        tipo_personal = StaffType.query.filter_by(nombre="Personal Fijo").one()
        menu = MenuType.query.filter_by(nombre="General").one()
        db.session.add_all([
            Staff(dni="20000001", nombre="Ana", apellido="Alvarez",
                  tipo_personal_id=tipo_personal.id, tipo_menu_id=menu.id),
            Staff(dni="20000002", nombre="Zoe", apellido="Zapata",
                  tipo_personal_id=tipo_personal.id, tipo_menu_id=menu.id),
        ])
        db.session.commit()
        admin = db.session.get(User, admin_id)
    _ajustar(flask_app, admin, items_por_pagina=1)

    login(email_de(admin_id))
    # Listado del equipo en /admin/personal/ (filtros + orden apellido asc).
    # El seed demo ya trae personal: el esperado se calcula desde la base
    # con el mismo orden de la vista, igual que en el test de usuarios.
    resp = client.get("/admin/personal/?page=2")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    with flask_app.app_context():
        # Mismo filtro y orden que la vista (estado activo por defecto).
        ordenados = Staff.query.filter_by(activo=True).order_by(
            Staff.apellido, Staff.nombre, Staff.id).all()
        esperado = ordenados[1]
        assert esperado.apellido in html
        for otro in [s for s in ordenados if s.id != esperado.id][:2]:
            assert otro.apellido not in html


def test_tipos_menu_paginan_y_fuera_de_rango_mantiene_nav(
    flask_app, client, make_user, login, email_de
):
    admin_id = make_user("Administrador")
    with flask_app.app_context():
        admin = db.session.get(User, admin_id)
    _ajustar(flask_app, admin, items_por_pagina=1)

    login(email_de(admin_id))
    # Seeds: Celiaco, General, Vegetariano (ordenados por nombre).
    resp = client.get("/tipos-menu/?page=2")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "General" in html
    assert "Celiaco" not in html
    assert "Vegetariano" not in html

    # Fuera de rango con registros en total: sin mensaje de vacío y con nav.
    resp = client.get("/tipos-menu/?page=99")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "No hay tipos de menú cargados." not in html
    assert 'aria-label="Paginación"' in html
