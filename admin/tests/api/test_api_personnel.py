"""Pruebas de consulta y alcance de la API de personal."""

from datetime import date

from app.database.models import (
    Delivery,
    FoodType,
    MenuType,
    Request,
    RequestCondition,
    RequestDetail,
    RequestState,
    Sector,
    Staff,
    StaffType,
    User,
)
from app.extensions import db
from tests.api.api_helpers import api_auth, assert_error


def _crear_sector(flask_app, nombre):
    with flask_app.app_context():
        sector = Sector(nombre=nombre)
        db.session.add(sector)
        db.session.commit()
        return sector.id


def _crear_persona(flask_app, sector_id, tipo, dni, nombre, apellido, activo=True):
    with flask_app.app_context():
        tipo_personal = StaffType.query.filter_by(nombre=tipo).one()
        menu = MenuType.query.filter_by(nombre="General").one()
        persona = Staff(
            dni=dni,
            nombre=nombre,
            apellido=apellido,
            activo=activo,
            tipo_personal_id=tipo_personal.id,
            tipo_menu_id=menu.id,
            sector_id=sector_id,
        )
        db.session.add(persona)
        db.session.commit()
        return persona.id


def test_jefe_solo_ve_su_sector_y_residentes(flask_app, client, api_auth):
    propio = _crear_sector(flask_app, "Sector propio")
    ajeno = _crear_sector(flask_app, "Sector ajeno")
    fijo = _crear_persona(
        flask_app, propio, "Personal Fijo", "30111111", "Ana", "Propia"
    )
    _crear_persona(
        flask_app, ajeno, "Personal Fijo", "30222222", "Bruno", "Ajeno"
    )
    residente = _crear_persona(
        flask_app, None, "Residente", "30333333", "Carla", "Residente"
    )
    _crear_persona(
        flask_app, propio, "Personal Fijo", "30444444", "Diego", "Inactivo", False
    )

    respuesta = client.get(
        "/api/personnel",
        headers=api_auth("Jefe de Servicio", sector_id=propio),
    )

    assert respuesta.status_code == 200
    ids = {item["id"] for item in respuesta.get_json()["items"]}
    assert ids == {fijo, residente}


def test_nombre_apellido_y_q_se_aplican_como_filtros(client, flask_app, api_auth):
    sector = _crear_sector(flask_app, "Sector filtros")
    ana = _crear_persona(
        flask_app, sector, "Personal Fijo", "30555555", "Ana María", "Gómez"
    )
    _crear_persona(
        flask_app, sector, "Personal Fijo", "30666666", "Ana", "Pérez"
    )
    headers = api_auth("Servicio de Alimentacion")

    respuesta = client.get(
        "/api/personnel?nombre=Ana&apellido=Gómez&q=María",
        headers=headers,
    )

    assert respuesta.status_code == 200
    assert [item["id"] for item in respuesta.get_json()["items"]] == [ana]


def test_personal_global_pagina_como_maximo_25(client, flask_app, api_auth):
    sector = _crear_sector(flask_app, "Sector paginado")
    for indice in range(26):
        _crear_persona(
            flask_app,
            sector,
            "Personal Fijo",
            f"31{indice:06d}",
            f"Nombre {indice}",
            "Paginado",
        )

    respuesta = client.get(
        "/api/personnel?per_page=25",
        headers=api_auth("Sector Comedor"),
    )

    assert respuesta.status_code == 200
    assert respuesta.get_json()["por_pagina"] == 25
    assert len(respuesta.get_json()["items"]) == 25


def test_detalle_y_listado_por_sector_respetan_el_alcance(
    client, flask_app, api_auth
):
    propio = _crear_sector(flask_app, "Sector detalle propio")
    ajeno = _crear_sector(flask_app, "Sector detalle ajeno")
    persona = _crear_persona(
        flask_app, propio, "Personal Fijo", "30777777", "Elena", "Propia"
    )
    otra = _crear_persona(
        flask_app, ajeno, "Personal Fijo", "30888888", "Fabio", "Ajeno"
    )
    headers = api_auth("Jefe de Servicio", sector_id=propio)

    assert client.get(f"/api/personnel/{persona}", headers=headers).status_code == 200
    assert_error(client.get(f"/api/personnel/{otra}", headers=headers), 403)
    assert client.get(
        f"/api/sectors/{propio}/personnel", headers=headers
    ).status_code == 200
    assert_error(
        client.get(f"/api/sectors/{ajeno}/personnel", headers=headers), 403
    )


def test_sector_inexistente_devuelve_404(client, api_auth):
    headers = api_auth("Servicio de Alimentacion")
    assert_error(client.get("/api/sectors/999999/personnel", headers=headers), 404)


def test_filtros_invalidos_devuelven_400(client, api_auth):
    headers = api_auth("Sector Comedor")
    assert_error(client.get("/api/personnel?estado=otro", headers=headers), 400)
    assert_error(client.get("/api/personnel?per_page=26", headers=headers), 400)


def test_jefe_crea_personal_fijo_en_su_sector(client, flask_app, api_auth):
    sector = _crear_sector(flask_app, "Sector alta")
    with flask_app.app_context():
        tipo = StaffType.query.filter_by(nombre="Personal Fijo").one()
        menu = MenuType.query.filter_by(nombre="General").one()
    headers = api_auth("Jefe de Servicio", sector_id=sector)

    respuesta = client.post(
        "/api/personnel",
        json={
            "dni": "30999999",
            "nombre": "Gabriela",
            "apellido": "Alta",
            "tipo_personal_id": tipo.id,
            "tipo_menu_id": menu.id,
            "sector_id": sector,
        },
        headers=headers,
    )

    assert respuesta.status_code == 201
    persona = respuesta.get_json()
    assert persona["sector"]["id"] == sector
    assert persona["activo"] is True


def test_jefe_no_puede_crear_personal_fuera_de_su_sector(
    client, flask_app, api_auth
):
    propio = _crear_sector(flask_app, "Sector propio para alta")
    ajeno = _crear_sector(flask_app, "Sector ajeno para alta")
    with flask_app.app_context():
        tipo = StaffType.query.filter_by(nombre="Personal Fijo").one()
        menu = MenuType.query.filter_by(nombre="General").one()
    respuesta = client.post(
        "/api/personnel",
        json={
            "dni": "30999998",
            "nombre": "Gabriela",
            "apellido": "Ajena",
            "tipo_personal_id": tipo.id,
            "tipo_menu_id": menu.id,
            "sector_id": ajeno,
        },
        headers=api_auth("Jefe de Servicio", sector_id=propio),
    )
    assert_error(respuesta, 403)


def test_jefe_no_puede_crear_residente(client, flask_app, api_auth):
    sector = _crear_sector(flask_app, "Sector sin residentes")
    with flask_app.app_context():
        tipo = StaffType.query.filter_by(nombre="Residente").one()
        menu = MenuType.query.filter_by(nombre="General").one()
    respuesta = client.post(
        "/api/personnel",
        json={
            "dni": "30988888",
            "nombre": "Hugo",
            "apellido": "Residente",
            "tipo_personal_id": tipo.id,
            "tipo_menu_id": menu.id,
        },
        headers=api_auth("Jefe de Servicio", sector_id=sector),
    )
    assert_error(respuesta, 403)


def test_alimentacion_crea_residente_y_rechaza_dni_duplicado(
    client, flask_app, api_auth
):
    with flask_app.app_context():
        tipo = StaffType.query.filter_by(nombre="Residente").one()
        menu = MenuType.query.filter_by(nombre="General").one()
    headers = api_auth("Servicio de Alimentacion")
    cuerpo = {
        "dni": "30977777",
        "nombre": "Irene",
        "apellido": "Residente",
        "tipo_personal_id": tipo.id,
        "tipo_menu_id": menu.id,
    }

    creado = client.post("/api/personnel", json=cuerpo, headers=headers)
    assert creado.status_code == 201
    assert creado.get_json()["sector"] is None
    assert_error(client.post("/api/personnel", json=cuerpo, headers=headers), 409)


def test_alimentacion_actualiza_y_cambia_tipo_de_personal(
    client, flask_app, api_auth
):
    sector = _crear_sector(flask_app, "Sector modificación")
    residente = _crear_persona(
        flask_app, None, "Residente", "30966666", "Irene", "Residente"
    )
    fijo = _crear_persona(
        flask_app, sector, "Personal Fijo", "30955555", "Jorge", "Fijo"
    )
    with flask_app.app_context():
        residente_tipo = StaffType.query.filter_by(nombre="Residente").one()
        fijo_tipo = StaffType.query.filter_by(nombre="Personal Fijo").one()
        menu = MenuType.query.filter_by(nombre="General").one()
    headers = api_auth("Servicio de Alimentacion")

    convertido = client.put(
        f"/api/personnel/{residente}",
        json={
            "dni": "30966666",
            "nombre": "Irene Actualizada",
            "apellido": "Fija",
            "tipo_personal_id": fijo_tipo.id,
            "tipo_menu_id": menu.id,
            "sector_id": sector,
        },
        headers=headers,
    )
    assert convertido.status_code == 200
    assert convertido.get_json()["sector"]["id"] == sector

    vuelto_residente = client.put(
        f"/api/personnel/{fijo}",
        json={
            "dni": "30955555",
            "nombre": "Jorge",
            "apellido": "Residente",
            "tipo_personal_id": residente_tipo.id,
            "tipo_menu_id": menu.id,
        },
        headers=headers,
    )
    assert vuelto_residente.status_code == 200
    assert vuelto_residente.get_json()["sector"] is None


def test_jefe_no_puede_modificar_residente_ni_trasladar_personal(
    client, flask_app, api_auth
):
    propio = _crear_sector(flask_app, "Sector propio modificación")
    ajeno = _crear_sector(flask_app, "Sector ajeno modificación")
    persona = _crear_persona(
        flask_app, propio, "Personal Fijo", "30944444", "Laura", "Fija"
    )
    with flask_app.app_context():
        tipo = StaffType.query.filter_by(nombre="Personal Fijo").one()
        menu = MenuType.query.filter_by(nombre="General").one()
    headers = api_auth("Jefe de Servicio", sector_id=propio)

    respuesta = client.put(
        f"/api/personnel/{persona}",
        json={
            "dni": "30944444",
            "nombre": "Laura",
            "apellido": "Trasladada",
            "tipo_personal_id": tipo.id,
            "tipo_menu_id": menu.id,
            "sector_id": ajeno,
        },
        headers=headers,
    )
    assert_error(respuesta, 403)


def test_modificacion_rechaza_dni_duplicado_y_persona_inexistente(
    client, flask_app, api_auth
):
    sector = _crear_sector(flask_app, "Sector conflicto")
    _crear_persona(
        flask_app, sector, "Personal Fijo", "30933333", "Marta", "Una"
    )
    segunda = _crear_persona(
        flask_app, sector, "Personal Fijo", "30922222", "Nora", "Dos"
    )
    with flask_app.app_context():
        tipo = StaffType.query.filter_by(nombre="Personal Fijo").one()
        menu = MenuType.query.filter_by(nombre="General").one()
    headers = api_auth("Servicio de Alimentacion")

    respuesta = client.put(
        f"/api/personnel/{segunda}",
        json={
            "dni": "30933333",
            "nombre": "Nora",
            "apellido": "Duplicada",
            "tipo_personal_id": tipo.id,
            "tipo_menu_id": menu.id,
            "sector_id": sector,
        },
        headers=headers,
    )
    assert_error(respuesta, 409)
    assert_error(
        client.put(
            "/api/personnel/999999",
            json={
                "dni": "30911111",
                "nombre": "Persona",
                "apellido": "Inexistente",
                "tipo_personal_id": tipo.id,
                "tipo_menu_id": menu.id,
                "sector_id": sector,
            },
            headers=headers,
        ),
        404,
    )


def test_eliminar_sin_historial_hace_baja_fisica(client, flask_app, api_auth):
    sector = _crear_sector(flask_app, "Sector baja física")
    persona = _crear_persona(
        flask_app, sector, "Personal Fijo", "30900001", "Rosa", "Sin Historial"
    )
    respuesta = client.delete(
        f"/api/personnel/{persona}",
        headers=api_auth("Servicio de Alimentacion"),
    )

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {
        "id": persona,
        "eliminado": True,
        "activo": None,
    }
    with flask_app.app_context():
        assert db.session.get(Staff, persona) is None


def test_eliminar_con_entrega_hace_baja_logica(client, flask_app, api_auth):
    sector = _crear_sector(flask_app, "Sector baja lógica")
    persona = _crear_persona(
        flask_app, sector, "Personal Fijo", "30900002", "Sonia", "Con Historial"
    )
    headers = api_auth(
        "Servicio de Alimentacion",
        email="alimentacion-baja@test.com",
    )
    with flask_app.app_context():
        usuario = User.query.filter_by(email="alimentacion-baja@test.com").one()
        db.session.add(Delivery(usuario_id=usuario.id, responsable_id=persona))
        db.session.commit()

    respuesta = client.delete(f"/api/personnel/{persona}", headers=headers)

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {
        "id": persona,
        "eliminado": False,
        "activo": False,
    }
    with flask_app.app_context():
        persona_db = db.session.get(Staff, persona)
        assert persona_db is not None
        assert persona_db.activo is False


def test_eliminar_con_pedido_historico_hace_baja_logica(
    client, flask_app, api_auth
):
    sector = _crear_sector(flask_app, "Sector baja por pedido")
    persona = _crear_persona(
        flask_app, sector, "Personal Fijo", "30900005", "Valeria", "Pedido"
    )
    headers = api_auth(
        "Servicio de Alimentacion",
        email="alimentacion-pedido@test.com",
    )
    with flask_app.app_context():
        usuario = User.query.filter_by(email="alimentacion-pedido@test.com").one()
        estado = RequestState.query.filter_by(nombre="Confirmado").one()
        comida = FoodType.query.filter_by(nombre="Almuerzo").one()
        menu = MenuType.query.filter_by(nombre="General").one()
        condicion = RequestCondition.query.filter_by(nombre="Regular").one()
        pedido = Request(
            fecha=date(2026, 1, 1),
            sector_id=sector,
            estado_pedido_id=estado.id,
            creado_por_id=usuario.id,
        )
        db.session.add(pedido)
        db.session.flush()
        db.session.add(
            RequestDetail(
                pedido_id=pedido.id,
                tipo_comida_id=comida.id,
                persona_id=persona,
                tipo_menu_id=menu.id,
                condicion_id=condicion.id,
            )
        )
        db.session.commit()

    respuesta = client.delete(f"/api/personnel/{persona}", headers=headers)

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {
        "id": persona,
        "eliminado": False,
        "activo": False,
    }
    with flask_app.app_context():
        persona_db = db.session.get(Staff, persona)
        assert persona_db is not None
        assert persona_db.activo is False


def test_jefe_no_puede_eliminar_residente_ni_personal_ajeno(
    client, flask_app, api_auth
):
    propio = _crear_sector(flask_app, "Sector propio baja")
    ajeno = _crear_sector(flask_app, "Sector ajeno baja")
    residente = _crear_persona(
        flask_app, None, "Residente", "30900003", "Tomas", "Residente"
    )
    ajeno_persona = _crear_persona(
        flask_app, ajeno, "Personal Fijo", "30900004", "Ursula", "Ajena"
    )
    headers = api_auth("Jefe de Servicio", sector_id=propio)

    assert_error(client.delete(f"/api/personnel/{residente}", headers=headers), 403)
    assert_error(
        client.delete(f"/api/personnel/{ajeno_persona}", headers=headers),
        403,
    )


def test_eliminar_persona_inexistente_devuelve_404(client, api_auth):
    assert_error(
        client.delete(
            "/api/personnel/999999",
            headers=api_auth("Servicio de Alimentacion"),
        ),
        404,
    )
