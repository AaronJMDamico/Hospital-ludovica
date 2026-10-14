"""Validación y reglas de negocio de los pedidos del Jefe de Servicio."""
from datetime import date

import pytest

from app.database.models import (
    FoodType,
    MenuType,
    Quota,
    Request,
    RequestCondition,
    RequestState,
    Sector,
    Staff,
    StaffType,
    User,
)
from app.extensions import db
from app.services.api.requests import ErrorPedido, crear_pedidos
from app.utils.api.validators.requests import (
    validar_actualizacion_pedido,
    validar_creacion_pedidos,
    validar_filtros_pedidos,
)
from tests.api.api_helpers import api_auth, assert_error


def _crear_sector(flask_app, nombre):
    with flask_app.app_context():
        sector = Sector(nombre=nombre)
        db.session.add(sector)
        db.session.commit()
        return sector.id


def _crear_personal(
    flask_app, sector_id, tipo_nombre, email_suffix, *, activo=True
):
    with flask_app.app_context():
        tipo = StaffType.query.filter_by(nombre=tipo_nombre).one()
        menu = MenuType.query.filter_by(nombre="Vegetariano").one()
        persona = Staff(
            dni=f"7{email_suffix:07d}",
            nombre="Persona",
            apellido=f"Test {email_suffix}",
            activo=activo,
            tipo_personal_id=tipo.id,
            tipo_menu_id=menu.id,
            sector_id=sector_id,
        )
        db.session.add(persona)
        db.session.commit()
        return persona.id, menu.id


def test_validar_body_de_pedido_impide_sector_y_datos_calculados():
    cuerpo = {
        "fecha_inicio": "2026-10-12",
        "fecha_fin": "2026-10-13",
        "sector_id": 99,
        "items": [
            {"persona_id": 1, "tipo_comida": "almuerzo"},
            {"persona_id": 1, "tipo_comida": "ALMUERZO"},
        ],
    }

    datos, errores = validar_creacion_pedidos(cuerpo)

    assert datos["items"] == [
        {"persona_id": 1, "tipo_comida": "Almuerzo"}
    ]
    assert "sector_id" in errores
    assert any("repetirse" in mensaje for mensaje in errores.values())

    datos, errores = validar_actualizacion_pedido(
        {"sector_id": 5, "items": [{"persona_id": 1, "tipo_comida": "Cena"}]}
    )
    assert datos["items"] == [{"persona_id": 1, "tipo_comida": "Cena"}]
    assert "sector_id" in errores


def test_validar_filtros_pedidos_y_rango_invalido():
    filtros, errores = validar_filtros_pedidos(
        {
            "fecha_inicio": "2026-10-20",
            "fecha_fin": "2026-10-19",
            "tipo_comida": "almuerzo",
            "estado": "confirmado",
        }
    )

    assert filtros["tipo_comida"] == "Almuerzo"
    assert filtros["estado"] == "Confirmado"
    assert "fecha_fin" in errores

    filtros, errores = validar_filtros_pedidos(
        {
            "fecha_inicio": "2026-10-13",
            "fecha_fin": "",
            "tipo_comida": "",
            "estado": "",
        }
    )
    assert errores == {}
    assert filtros["fecha_inicio"] == date(2026, 10, 13)
    assert filtros["fecha_fin"] is None
    assert filtros["tipo_comida"] is None
    assert filtros["estado"] is None

    datos, errores = validar_creacion_pedidos(
        {
            "fecha_inicio": "2026-10-01",
            "fecha_fin": "2026-11-01",
            "items": [{"persona_id": 1, "tipo_comida": "Cena"}],
        }
    )
    assert datos["fecha_inicio"] == date(2026, 10, 1)
    assert "fecha_fin" in errores


def test_crea_un_pedido_diario_por_fecha_y_calcula_menu_y_cupo(
    flask_app, make_user
):
    sector_id = _crear_sector(flask_app, "Sector pedidos diario")
    otra_persona, menu_id = _crear_personal(
        flask_app, sector_id, "Personal Fijo", 101
    )
    segunda_persona, _ = _crear_personal(
        flask_app, sector_id, "Personal Fijo", 102
    )
    residente, _ = _crear_personal(flask_app, None, "Residente", 103)
    actor_id = make_user("Jefe de Servicio", sector_id=sector_id)

    with flask_app.app_context():
        actor = db.session.get(User, actor_id)
        almuerzo = FoodType.query.filter_by(nombre="Almuerzo").one()
        db.session.add(
            Quota(sector_id=sector_id, tipo_comida_id=almuerzo.id, cantidad=1)
        )
        db.session.commit()

        pedidos = crear_pedidos(
            actor,
            sector_id,
            date(2026, 10, 12),
            date(2026, 10, 13),
            [
                {"persona_id": otra_persona, "tipo_comida": "Almuerzo"},
                {"persona_id": segunda_persona, "tipo_comida": "Almuerzo"},
                {"persona_id": residente, "tipo_comida": "Almuerzo"},
            ],
        )

        assert [pedido.fecha for pedido in pedidos] == [
            date(2026, 10, 12),
            date(2026, 10, 13),
        ]
        assert {pedido.estado_pedido.nombre for pedido in pedidos} == {"Confirmado"}
        for pedido in pedidos:
            assert len(pedido.detalles) == 3
            assert {
                detalle.persona.tipo_personal.nombre for detalle in pedido.detalles
            } == {"Personal Fijo", "Residente"}
            assert all(detalle.tipo_menu_id == menu_id for detalle in pedido.detalles)
            assert sum(
                detalle.condicion.nombre == "Regular"
                for detalle in pedido.detalles
            ) == 1
            assert sum(
                detalle.condicion.nombre == "Excepcion"
                for detalle in pedido.detalles
            ) == 2

        assert Request.query.filter_by(sector_id=sector_id).count() == 2
        assert RequestCondition.query.count() >= 2


def test_rechaza_personal_fijo_de_otro_sector_e_inactivo(flask_app, make_user):
    sector_id = _crear_sector(flask_app, "Sector autorizado")
    otro_sector_id = _crear_sector(flask_app, "Sector ajeno")
    personal_ajeno, _ = _crear_personal(
        flask_app, otro_sector_id, "Personal Fijo", 201
    )
    personal_inactivo, _ = _crear_personal(
        flask_app, sector_id, "Personal Fijo", 202, activo=False
    )
    actor_id = make_user("Jefe de Servicio", sector_id=sector_id)

    with flask_app.app_context():
        actor = db.session.get(User, actor_id)
        for persona_id in (personal_ajeno, personal_inactivo):
            with pytest.raises(ErrorPedido) as error:
                crear_pedidos(
                    actor,
                    sector_id,
                    date(2026, 10, 12),
                    date(2026, 10, 12),
                    [{"persona_id": persona_id, "tipo_comida": "Almuerzo"}],
                )
            assert error.value.codigo == 400
        assert Request.query.filter_by(sector_id=sector_id).count() == 0


def test_api_crea_lista_detalla_y_elimina_pedido_y_lista_personal(
    flask_app, client, api_auth
):
    sector_id = _crear_sector(flask_app, "Sector API pedidos")
    personal_id, menu_id = _crear_personal(
        flask_app, sector_id, "Personal Fijo", 301
    )
    residente_id, _ = _crear_personal(
        flask_app, None, "Residente", 302
    )
    headers = api_auth("Jefe de Servicio", sector_id=sector_id)
    cuerpo = {
        "periodicidad": "diaria",
        "fecha_inicio": "2026-11-12",
        "fecha_fin": "2026-11-12",
        "items": [
            {"persona_id": personal_id, "tipo_comida": "Almuerzo"},
            {"persona_id": residente_id, "tipo_comida": "Cena"},
        ],
    }

    creado = client.post("/api/requests", json=cuerpo, headers=headers)

    assert creado.status_code == 201, creado.get_data(as_text=True)
    pedido = creado.get_json()["items"][0]
    assert pedido["estado"] == "Confirmado"
    assert {item["tipo_menu"]["id"] for item in pedido["items"]} == {menu_id}

    listado = client.get("/api/requests?page=1", headers=headers)

    assert listado.status_code == 200
    datos_listado = listado.get_json()
    assert datos_listado["total"] == 1
    assert datos_listado["resumen"]["pedidos"] == 1
    assert datos_listado["resumen"]["por_estado"] == [
        {"estado": "Confirmado", "pedidos": 1}
    ]
    assert {
        fila["tipo_comida"] for fila in datos_listado["resumen"]["por_tipo_comida"]
    } == {"Almuerzo", "Cena"}

    detalle = client.get(f"/api/requests/{pedido['id']}", headers=headers)
    assert detalle.status_code == 200
    assert len(detalle.get_json()["items"]) == 2

    personal = client.get("/api/personnel", headers=headers)
    assert personal.status_code == 200
    assert {
        persona["id"] for persona in personal.get_json()["items"]
    } == {personal_id, residente_id}

    actualizado = client.put(
        f"/api/requests/{pedido['id']}",
        json={
            "items": [
                {"persona_id": personal_id, "tipo_comida": "Desayuno"}
            ]
        },
        headers=headers,
    )
    assert actualizado.status_code == 200, actualizado.get_data(as_text=True)
    assert len(actualizado.get_json()["items"]) == 1
    assert actualizado.get_json()["items"][0]["tipo_comida"]["nombre"] == "Desayuno"

    eliminado = client.delete(
        f"/api/requests/{pedido['id']}", headers=headers
    )
    assert eliminado.status_code == 200
    assert eliminado.get_json()["eliminado"] is True


def test_api_pedido_ajeno_es_404_y_pedido_procesado_no_se_edita(
    flask_app, client, api_auth
):
    sector_id = _crear_sector(flask_app, "Sector API propio")
    otro_sector_id = _crear_sector(flask_app, "Sector API ajeno")
    personal_id, _ = _crear_personal(
        flask_app, sector_id, "Personal Fijo", 401
    )
    cabecera = api_auth("Jefe de Servicio", sector_id=sector_id)
    otro_jefe = api_auth(
        "Jefe de Servicio",
        email="jefe-ajeno@test.com",
        sector_id=otro_sector_id,
    )
    creado = client.post(
        "/api/requests",
        json={
            "periodicidad": "diaria",
            "fecha_inicio": "2026-11-13",
            "fecha_fin": "2026-11-13",
            "items": [{"persona_id": personal_id, "tipo_comida": "Cena"}],
        },
        headers=cabecera,
    )
    assert creado.status_code == 201, creado.get_data(as_text=True)
    pedido_id = creado.get_json()["items"][0]["id"]

    assert_error(client.get(f"/api/requests/{pedido_id}", headers=otro_jefe), 403)

    with flask_app.app_context():
        pedido = db.session.get(Request, pedido_id)
        pedido.estado_pedido = RequestState.query.filter_by(
            nombre="Autorizado"
        ).one()
        db.session.commit()

    respuesta = client.put(
        f"/api/requests/{pedido_id}",
        json={"items": [{"persona_id": personal_id, "tipo_comida": "Cena"}]},
        headers=cabecera,
    )
    assert_error(respuesta, 409)
    assert_error(
        client.delete(f"/api/requests/{pedido_id}", headers=cabecera), 409
    )
