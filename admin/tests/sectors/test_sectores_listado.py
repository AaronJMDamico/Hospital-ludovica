"""Listado de sectores: filtros, orden y permisos."""
from datetime import datetime

from app.database.models import Permission, Role, RolePermission, Sector, User
from app.extensions import db
from tests.constantes import ADMIN_EMAIL


def _login_as(client, user_id):
    with client.session_transaction() as session:
        session["user_id"] = user_id


def _admin_id():
    return db.session.scalar(
        db.select(User.id).where(User.email == ADMIN_EMAIL)
    )


def test_listado_filtra_por_nombre_y_estado(flask_app, client):
    with flask_app.app_context():
        db.session.add_all(
            [
                Sector(nombre="Filtro Alfa", activo=True),
                Sector(nombre="Filtro Beta", activo=False),
            ]
        )
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)

    response = client.get("/sectores/?nombre=Filtro&estado=inactivo")

    assert response.status_code == 200
    assert b"Filtro Beta" in response.data
    assert b"Filtro Alfa" not in response.data


def test_listado_filtra_por_jefe_asignado(flask_app, client, make_user):
    with flask_app.app_context():
        sector_jefe = Sector(nombre="Sector Jefe Filtro")
        sector_otro = Sector(nombre="Sector Sin Jefe Filtro")
        db.session.add_all([sector_jefe, sector_otro])
        db.session.commit()
        jefe_id = make_user("Jefe de Servicio")
        db.session.get(User, jefe_id).sector_id = sector_jefe.id
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)

    response = client.get(f"/sectores/?jefe={jefe_id}")

    assert response.status_code == 200
    assert b"Sector Jefe Filtro" in response.data
    assert b"Sector Sin Jefe Filtro" not in response.data


def test_listado_ordena_nombre_ascendente_y_descendente(flask_app, client):
    with flask_app.app_context():
        db.session.add_all(
            [
                Sector(nombre="Orden Alfa"),
                Sector(nombre="Orden Zeta"),
            ]
        )
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)

    asc = client.get("/sectores/?nombre=Orden&ordenar=nombre&sentido=asc").data
    desc = client.get("/sectores/?nombre=Orden&ordenar=nombre&sentido=desc").data

    assert asc.index(b"Orden Alfa") < asc.index(b"Orden Zeta")
    assert desc.index(b"Orden Zeta") < desc.index(b"Orden Alfa")


def test_listado_ordena_por_fecha_de_creacion(flask_app, client):
    with flask_app.app_context():
        db.session.add_all(
            [
                Sector(
                    nombre="Fecha Viejo",
                    fecha_creacion=datetime(2025, 1, 1),
                ),
                Sector(
                    nombre="Fecha Nuevo",
                    fecha_creacion=datetime(2026, 1, 1),
                ),
            ]
        )
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)

    asc = client.get(
        "/sectores/?nombre=Fecha&ordenar=fecha_creacion&sentido=asc"
    ).data
    desc = client.get(
        "/sectores/?nombre=Fecha&ordenar=fecha_creacion&sentido=desc"
    ).data

    assert asc.index(b"Fecha Viejo") < asc.index(b"Fecha Nuevo")
    assert desc.index(b"Fecha Nuevo") < desc.index(b"Fecha Viejo")


def test_listado_pagina_los_resultados(flask_app, client):
    with flask_app.app_context():
        db.session.add_all(
            [Sector(nombre=f"Pagina Item {numero:02}") for numero in range(27)]
        )
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, admin_id)

    response = client.get("/sectores/?nombre=Pagina+Item")

    assert response.status_code == 200
    assert b"Pagina Item 00" in response.data
    assert b"Pagina Item 24" in response.data
    assert b"Pagina Item 25" not in response.data
    assert b"Pagina Item 26" not in response.data
    assert b"25 sectores" in response.data
    assert b"aria-label=\"Paginaci\xc3\xb3n\"" in response.data

    segunda_pagina = client.get(
        "/sectores/?nombre=Pagina+Item&page=2"
    )

    assert segunda_pagina.status_code == 200
    assert b"Pagina Item 25" in segunda_pagina.data
    assert b"Pagina Item 26" in segunda_pagina.data
    assert b"Pagina Item 24" not in segunda_pagina.data
    assert b"27 resultados" in segunda_pagina.data


def test_listado_sectores_solo_es_accesible_por_administrador(
    flask_app, client, make_user
):
    jefe_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        jefe = db.session.get(User, jefe_id)
        permiso = Permission.query.filter_by(nombre="sector_index").one()
        db.session.add(
            RolePermission(rol_id=jefe.rol_id, permiso_id=permiso.id)
        )
        db.session.commit()
        admin_id = _admin_id()
    _login_as(client, jefe_id)
    assert client.get("/sectores/").status_code == 403

    _login_as(client, admin_id)
    response = client.get("/sectores/")
    assert response.status_code == 200
    assert b'href="/sectores/nuevo"' in response.data


def test_admin_puede_crear_sector_sin_permiso_sector_new(
    flask_app, client
):
    with flask_app.app_context():
        admin = db.session.get(User, _admin_id())
        permiso = Permission.query.filter_by(nombre="sector_new").one()
        db.session.execute(
            db.delete(RolePermission).where(
                RolePermission.rol_id == admin.rol_id,
                RolePermission.permiso_id == permiso.id,
            )
        )
        admin_id = admin.id
        db.session.commit()
    _login_as(client, admin_id)

    response = client.get("/sectores/")

    assert response.status_code == 200
    assert b'href="/sectores/nuevo"' in response.data
    assert client.get("/sectores/nuevo").status_code == 200


def test_listado_rechaza_filtros_de_orden_invalidos(flask_app, client):
    with flask_app.app_context():
        admin_id = _admin_id()
    _login_as(client, admin_id)

    assert client.get("/sectores/?ordenar=desconocido").status_code == 400
    assert client.get("/sectores/?sentido=sideways").status_code == 400
    assert client.get("/sectores/?estado=otro").status_code == 400
