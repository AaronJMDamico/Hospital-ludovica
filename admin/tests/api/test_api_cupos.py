"""Consultas de solo lectura de cupos."""
import pytest

from app.database.models import (
    Configuration,
    Permission,
    Quota,
    RolePermission,
    User,
)
from app.extensions import db
from app.services.api.quotas import (
    cantidad_de_cupo,
    consulta_cupos,
    cupos_de_sector,
    obtener_cupo,
)
from app.database.seeds import seed_permisos
from tests.api.api_helpers import api_auth, assert_error, crear_sector
from tests.api.cupos_helpers import comida_id, crear_cupo


def _listar(client, headers, **parametros):
    return client.get("/api/quotas", headers=headers, query_string=parametros)


def _claves(response):
    return [
        (item["sector"]["nombre"], item["comida"])
        for item in response.get_json()["items"]
    ]


@pytest.mark.parametrize(
    "rol",
    [
        "Administrador",
        "Jefe de Servicio",
        "Servicio de Alimentacion",
        "Sector Comedor",
    ],
)
def test_servicio_de_cupos_es_solo_lectura(
    flask_app, client, api_auth, rol
):
    sector_id = crear_sector(flask_app, "Sector cupos")
    cupo_id = crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    comida_id_almuerzo = comida_id(flask_app, "Almuerzo")
    headers = api_auth(
        rol, sector_id=sector_id if rol == "Jefe de Servicio" else None
    )

    assert client.post(
        "/api/quotas",
        json={"sector_id": sector_id, "comida": "Cena", "cantidad": 3},
        headers=headers,
    ).status_code == 405
    assert client.put(
        f"/api/quotas/{cupo_id}",
        json={"sector_id": sector_id, "comida": "Almuerzo", "cantidad": 8},
        headers=headers,
    ).status_code == 405

    with flask_app.app_context():
        assert db.session.scalar(db.select(db.func.count(Quota.id))) == 1
        assert db.session.get(Quota, cupo_id).cantidad == 5
        assert Permission.query.filter(
            Permission.nombre.in_(("cupo_new", "cupo_update", "cupo_destroy"))
        ).count() == 0

    assert client.get(f"/api/quotas/{cupo_id}", headers=headers).status_code == 200
    with flask_app.app_context():
        assert cantidad_de_cupo(sector_id, comida_id_almuerzo) == 5
        assert cupos_de_sector(sector_id) == {comida_id_almuerzo: 5}
        assert obtener_cupo(sector_id, comida_id_almuerzo).id == cupo_id
        assert (
            db.session.scalars(consulta_cupos(sector_id=sector_id)).one().id
            == cupo_id
        )


def test_listado_de_cupos_filtra_ordena_y_pagina(flask_app, client, api_auth):
    zeta_id = crear_sector(flask_app, "Z Sector")
    alfa_id = crear_sector(flask_app, "A Sector")
    crear_cupo(flask_app, zeta_id, "Almuerzo", 1)
    crear_cupo(flask_app, alfa_id, "Cena", 2)
    crear_cupo(flask_app, alfa_id, "Desayuno", 3)
    headers = api_auth("Servicio de Alimentacion")

    assert _claves(_listar(client, headers)) == [
        ("A Sector", "Desayuno"),
        ("A Sector", "Cena"),
        ("Z Sector", "Almuerzo"),
    ]
    assert _claves(_listar(client, headers, sector=alfa_id)) == [
        ("A Sector", "Desayuno"),
        ("A Sector", "Cena"),
    ]
    assert _claves(_listar(client, headers, comida="Almuerzo")) == [
        ("Z Sector", "Almuerzo")
    ]
    assert_error(_listar(client, headers, sector="abc"), 400)
    assert_error(_listar(client, headers, comida="Brunch"), 400)

    with flask_app.app_context():
        Configuration.obtener().items_por_pagina = 2
        db.session.commit()
    primera = _listar(client, headers, page=1).get_json()
    segunda = _listar(client, headers, page=2).get_json()
    assert (
        len(primera["items"]),
        primera["total"],
        primera["paginas"],
    ) == (2, 3, 2)
    assert (len(segunda["items"]), segunda["pagina"]) == (1, 2)


def test_jefe_solo_consulta_cupos_de_su_sector(flask_app, client, api_auth):
    propio_id = crear_sector(flask_app, "Sector propio")
    ajeno_id = crear_sector(flask_app, "Sector ajeno")
    propio_cupo = crear_cupo(flask_app, propio_id, "Almuerzo", 5)
    ajeno_cupo = crear_cupo(flask_app, ajeno_id, "Almuerzo", 2)
    headers = api_auth("Jefe de Servicio", sector_id=propio_id)

    assert _claves(_listar(client, headers)) == [("Sector propio", "Almuerzo")]
    assert _listar(client, headers, sector=ajeno_id).status_code == 403
    assert client.get(
        f"/api/quotas/{propio_cupo}", headers=headers
    ).status_code == 200
    assert client.get(
        f"/api/quotas/{ajeno_cupo}", headers=headers
    ).status_code == 403
    assert client.post(
        "/api/quotas",
        json={"sector_id": propio_id, "comida": "Cena", "cantidad": 1},
        headers=headers,
    ).status_code == 405


def test_seed_elimina_permisos_anteriores_de_escritura_de_cupos(
    flask_app, make_user
):
    admin_id = make_user("Administrador")
    service_id = make_user("Servicio de Alimentacion")
    with flask_app.app_context():
        admin = db.session.get(User, admin_id)
        service = db.session.get(User, service_id)
        old_permissions = [
            Permission(nombre="cupo_new"),
            Permission(nombre="cupo_update"),
            Permission(nombre="cupo_destroy"),
        ]
        db.session.add_all(old_permissions)
        db.session.flush()
        db.session.add_all(
            [
                RolePermission(rol_id=admin.rol_id, permiso_id=p.id)
                for p in old_permissions
            ]
            + [
                RolePermission(rol_id=service.rol_id, permiso_id=p.id)
                for p in old_permissions
            ]
        )
        db.session.commit()

        seed_permisos()

        assert Permission.query.filter(
            Permission.nombre.in_(("cupo_new", "cupo_update", "cupo_destroy"))
        ).count() == 0
        assert RolePermission.query.filter(
            RolePermission.permiso_id.in_([p.id for p in old_permissions])
        ).count() == 0


def test_administrador_puede_consultar_cupos_por_la_api(
    flask_app, client, api_auth
):
    sector_id = crear_sector(flask_app, "Sector visible al administrador")
    cupo_id = crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    headers = api_auth("Administrador", email="admin-cupos@test.com")
    with flask_app.app_context():
        usuario = User.query.filter_by(email="admin-cupos@test.com").one()
        assert usuario.rol.nombre == "Administrador"

    assert _claves(_listar(client, headers)) == [
        ("Sector visible al administrador", "Almuerzo")
    ]
    assert client.get(f"/api/quotas/{cupo_id}", headers=headers).status_code == 200
