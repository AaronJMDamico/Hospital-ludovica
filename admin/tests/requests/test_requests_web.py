"""Pruebas de la interfaz web de pedidos del Jefe de Servicio."""
from app.database.models import (
    MenuType,
    Permission,
    Request,
    Role,
    RolePermission,
    Sector,
    Staff,
    StaffType,
)
from app.extensions import db


def _crear_sector(flask_app, nombre):
    with flask_app.app_context():
        sector = Sector(nombre=nombre)
        db.session.add(sector)
        db.session.commit()
        return sector.id


def _crear_personal(flask_app, sector_id, dni, apellido):
    with flask_app.app_context():
        tipo = StaffType.query.filter_by(nombre="Personal Fijo").one()
        menu = MenuType.query.filter_by(nombre="General").one()
        persona = Staff(
            dni=dni,
            nombre="Persona",
            apellido=apellido,
            activo=True,
            tipo_personal_id=tipo.id,
            tipo_menu_id=menu.id,
            sector_id=sector_id,
        )
        db.session.add(persona)
        db.session.commit()
        return persona.id


def test_jefe_puede_cargar_consultar_editar_y_borrar_pedido_web(
    flask_app, client, make_user, login
):
    sector_id = _crear_sector(flask_app, "Sector UI pedidos")
    persona_id = _crear_personal(flask_app, sector_id, "80808080", "Perez")
    make_user(
        "Jefe de Servicio",
        email="jefe-ui@test.com",
        sector_id=sector_id,
    )
    assert login("jefe-ui@test.com").status_code == 302

    inicio = client.get("/")
    assert "Gestión de pedidos de comida" in inicio.get_data(as_text=True)
    assert 'href="/pedidos/"' in inicio.get_data(as_text=True)
    assert "Jefatura de Servicio" in inicio.get_data(as_text=True)
    assert "Pedidos del sector" in inicio.get_data(as_text=True)
    assert "Sectores" in inicio.get_data(as_text=True)
    assert 'href="/pedidos/sector"' in inicio.get_data(as_text=True)
    assert "Sectores y servicios" not in inicio.get_data(as_text=True)

    mi_sector = client.get("/pedidos/sector")
    assert mi_sector.status_code == 200
    assert "Sector UI pedidos" in mi_sector.get_data(as_text=True)
    assert "Gestión de sectores" not in mi_sector.get_data(as_text=True)

    listado = client.get("/pedidos/")
    assert listado.status_code == 200
    assert "Pedidos de comida" in listado.get_data(as_text=True)
    assert "href=\"/pedidos/nuevo\"" in listado.get_data(as_text=True)

    filtrado = client.get(
        "/pedidos/?fecha_inicio=2026-12-01&fecha_fin=&tipo_comida=&estado="
    )
    assert filtrado.status_code == 200
    assert 'value="2026-12-01"' in filtrado.get_data(as_text=True)

    creado = client.post(
        "/pedidos/nuevo",
        data={
            "fecha_inicio": "2026-12-01",
            "fecha_fin": "2026-12-01",
            "persona_id": [str(persona_id)],
            "tipo_comida": ["Almuerzo"],
        },
    )
    assert creado.status_code == 302
    with flask_app.app_context():
        pedido = db.session.scalar(
            db.select(Request).where(Request.sector_id == sector_id)
        )
        pedido_id = pedido.id

    detalle = client.get(f"/pedidos/{pedido_id}")
    assert detalle.status_code == 200
    assert "Perez, Persona" in detalle.get_data(as_text=True)
    assert "Almuerzo" in detalle.get_data(as_text=True)

    actualizado = client.post(
        f"/pedidos/{pedido_id}/editar",
        data={
            "persona_id": [str(persona_id)],
            "tipo_comida": ["Cena"],
        },
    )
    assert actualizado.status_code == 302
    detalle_actualizado = client.get(f"/pedidos/{pedido_id}")
    assert "Cena" in detalle_actualizado.get_data(as_text=True)

    eliminado = client.post(f"/pedidos/{pedido_id}/eliminar")
    assert eliminado.status_code == 302
    with flask_app.app_context():
        assert db.session.get(Request, pedido_id) is None


def test_interfaz_pedidos_restringe_roles_y_aisla_sector(
    flask_app, client, make_user, login
):
    sector_id = _crear_sector(flask_app, "Sector UI propio")
    otro_sector_id = _crear_sector(flask_app, "Sector UI ajeno")
    make_user(
        "Jefe de Servicio",
        email="jefe-propio-ui@test.com",
        sector_id=sector_id,
    )
    make_user(
        "Jefe de Servicio",
        email="jefe-ajeno-ui@test.com",
        sector_id=otro_sector_id,
    )
    assert login("jefe-propio-ui@test.com").status_code == 302

    assert client.get("/pedidos/sector").status_code == 200
    assert "Sector UI propio" in client.get(
        "/pedidos/sector"
    ).get_data(as_text=True)
    assert "Sector UI ajeno" not in client.get(
        "/pedidos/sector"
    ).get_data(as_text=True)

    response = client.post(
        "/pedidos/nuevo",
        data={
            "fecha_inicio": "2026-12-02",
            "fecha_fin": "2026-12-02",
            "persona_id": ["999999"],
            "tipo_comida": ["Cena"],
        },
    )
    assert response.status_code == 400

    client.post("/auth/logout")
    make_user("Administrador", email="admin-ui@test.com")
    assert login("admin-ui@test.com").status_code == 302
    acceso_admin = client.get("/pedidos/")
    assert acceso_admin.status_code == 403
    assert "Pedidos de comida" not in client.get("/").get_data(as_text=True)


def test_jefe_gestiona_pedidos_sin_permiso_cacheado_en_base(
    flask_app, client, make_user, login
):
    sector_id = _crear_sector(flask_app, "Sector solo consulta")
    make_user(
        "Jefe de Servicio",
        email="jefe-sector-sin-permiso@test.com",
        sector_id=sector_id,
    )
    with flask_app.app_context():
        rol = Role.query.filter_by(nombre="Jefe de Servicio").one()
        permiso = Permission.query.filter_by(nombre="pedido_index").one()
        asociacion = RolePermission.query.filter_by(
            rol_id=rol.id,
            permiso_id=permiso.id,
        ).one()
        db.session.delete(asociacion)
        db.session.commit()

    assert login("jefe-sector-sin-permiso@test.com").status_code == 302
    inicio = client.get("/")
    assert "Pedidos del sector" in inicio.get_data(as_text=True)
    assert "/pedidos/" in inicio.get_data(as_text=True)

    sector = client.get("/pedidos/sector")
    assert sector.status_code == 200
    assert "Sector solo consulta" in sector.get_data(as_text=True)

    pedidos = client.get("/pedidos/")
    assert pedidos.status_code == 200
    assert "Pedidos de comida" in pedidos.get_data(as_text=True)
    assert "Cargar pedido" in pedidos.get_data(as_text=True)
