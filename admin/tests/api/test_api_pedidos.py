"""Tests de la API de pedidos del Jefe de Servicio (I14)."""
import itertools
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest

from app.database import models
from app.database.seeds import run_seeds
from app.extensions import db
from app.utils.api.validators.requests import MAX_DIAS_RANGO
from src.web import create_app
from tests.api.api_helpers import (
    api_auth,  # noqa: F401 (fixture)
    assert_error,
    bearer,
    crear_sector,
    obtener_token,
)
from tests.api.cupos_helpers import crear_cupo
from tests.constantes import PASSWORD

JEFE = "Jefe de Servicio"
ALIMENTACION = "Servicio de Alimentacion"
HOY = date.today()
SEQ = itertools.count(8_000_000)  # DNIs, emails y nombres únicos
FALTA = object()  # marca un campo a quitar del body
URL_PRUEBA = os.environ.get("TEST_DATABASE_URL", "")


def _dia(n=0):
    """Fecha ISO de hoy más n días."""
    return (HOY + timedelta(days=n)).isoformat()


def _persona(app, sector_id, tipo="Personal Fijo", menu="General",
             activo=True):
    """Crea una persona con DNI único y devuelve su id."""
    with app.app_context():
        persona = models.Staff(
            dni=str(next(SEQ)), nombre="Nombre", apellido="Apellido",
            activo=activo, sector_id=sector_id,
            tipo_personal_id=models.StaffType.query.filter_by(
                nombre=tipo).one().id,
            tipo_menu_id=models.MenuType.query.filter_by(
                nombre=menu).one().id)
        db.session.add(persona)
        db.session.commit()
        return persona.id


def _items(*ids, comida="Almuerzo"):
    """Ítems planos del body."""
    return [{"persona_id": i, "tipo_comida": comida} for i in ids]


def _cuerpo(items, inicio=0, dias=0, periodicidad="diaria"):
    """Body válido: rango desde hoy+inicio con `dias` días extra."""
    return {"periodicidad": periodicidad, "fecha_inicio": _dia(inicio),
            "fecha_fin": _dia(inicio + dias), "items": items}


def _post(client, headers, cuerpo):
    return client.post("/api/requests", json=cuerpo, headers=headers)


def _jefe(api_auth, sector_id):
    """Headers de un Jefe nuevo del sector."""
    return api_auth(JEFE, email=f"jefe{next(SEQ)}@t.com", sector_id=sector_id)


def _escenario(flask_app, api_auth, personas=1, cupo=None):
    """Sector con personas, cupo de almuerzo opcional y un Jefe."""
    sector_id = crear_sector(flask_app, f"Sector {next(SEQ)}")
    ids = [_persona(flask_app, sector_id) for _ in range(personas)]
    if cupo is not None:
        crear_cupo(flask_app, sector_id, "Almuerzo", cupo)
    return sector_id, ids, _jefe(api_auth, sector_id)


def _pedido(client, headers, ids, inicio=0):
    """Crea un pedido de un día y devuelve su id."""
    resp = _post(client, headers, _cuerpo(_items(*ids), inicio))
    assert resp.status_code == 201
    return resp.get_json()["items"][0]["id"]


def _estado(flask_app, pedido_id, nombre):
    """Cambia el estado de un pedido directamente en la base."""
    with flask_app.app_context():
        pedido = db.session.get(models.Request, pedido_id)
        pedido.estado_pedido_id = models.RequestState.query.filter_by(
            nombre=nombre).one().id
        db.session.commit()


def _condiciones(flask_app, pedido_id):
    """(persona, comida, condición, menú guardado) de cada detalle."""
    with flask_app.app_context():
        pedido = db.session.get(models.Request, pedido_id)
        return [(d.persona_id, d.tipo_comida.nombre, d.condicion.nombre,
                 d.tipo_menu.nombre) for d in pedido.detalles]


def _auditoria(flask_app, pedido_id, accion):
    """(usuario, detalle) del único registro de esa acción sobre el pedido."""
    with flask_app.app_context():
        fila = models.OperationHistory.query.filter_by(
            entidad="pedido", entidad_id=pedido_id, accion=accion).one()
        return fila.usuario_id, fila.detalle


# --- Creación ------------------------------------------------------------


def test_post_acceso(flask_app, client, api_auth):
    """Sin token 401; Servicio de Alimentación 403 y no crea nada."""
    sector_id, ids, _ = _escenario(flask_app, api_auth)
    for headers in ({}, bearer("inventado")):
        assert_error(_post(client, headers, {}), 401)
    assert_error(_post(client, api_auth(ALIMENTACION),
                       _cuerpo(_items(*ids))), 403)
    with flask_app.app_context():
        assert models.Request.query.filter_by(
            sector_id=sector_id).count() == 0


def test_post_diaria_semanal_y_mensual(flask_app, client, api_auth):
    """Forma del 201 y un pedido por día en semanal y mensual."""
    sector_id, ids, headers = _escenario(flask_app, api_auth, cupo=5)
    resp = _post(client, headers, _cuerpo(_items(*ids)))
    assert resp.status_code == 201
    pedido = resp.get_json()["items"][0]
    assert (pedido["sector"]["id"], pedido["fecha_pedido"],
            pedido["estado"]) == (sector_id, _dia(), "Confirmado")
    assert pedido["totales"]["solicitadas"] == 1
    item = pedido["items"][0]
    assert (item["persona"]["id"], item["tipo_comida"]["nombre"],
            item["tipo_menu"]["nombre"], item["condicion"],
            item["autorizada"]) == (ids[0], "Almuerzo", "General",
                                    "Regular", None)
    for inicio, dias, periodicidad, esperados in [
            (1, 6, "semanal", 7),
            (8, MAX_DIAS_RANGO - 1, "mensual", MAX_DIAS_RANGO)]:
        resp = _post(client, headers,
                     _cuerpo(_items(*ids), inicio, dias, periodicidad))
        assert resp.status_code == 201
        assert len(resp.get_json()["items"]) == esperados


BASE = {"periodicidad": "diaria", "fecha_inicio": _dia(),
        "fecha_fin": _dia(), "items": _items(999)}
ITEM = _items(999)[0]


@pytest.mark.parametrize("cambio,campo", [
    ({"periodicidad": FALTA}, "periodicidad"),
    ({"periodicidad": ""}, "periodicidad"),
    ({"periodicidad": "anual"}, "periodicidad"),
    ({"fecha_fin": _dia(1)}, "fecha_fin"),
    ({"periodicidad": "semanal", "fecha_fin": _dia(7)}, "fecha_fin"),
    ({"periodicidad": "mensual",
      "fecha_fin": _dia(MAX_DIAS_RANGO)}, "fecha_fin"),
    ({"fecha_fin": _dia(-1)}, "fecha_fin"),
    ({"sector": 1}, "cuerpo"),
    ({"items": FALTA}, "items"),
    ({"items": [{**ITEM, "persona_id": True}]}, "items[0].persona_id"),
    ({"items": [{**ITEM, "persona_id": "1"}]}, "items[0].persona_id"),
    ({"items": [{**ITEM, "persona_id": 0}]}, "items[0].persona_id"),
    ({"items": [{**ITEM, "tipo_comida": "Brunch"}]},
     "items[0].tipo_comida"),
    ({"items": [ITEM, ITEM]}, "items[1]"),
])
def test_post_validacion_400(flask_app, client, api_auth, cambio, campo):
    """Cada dato inválido responde 400 e indica el campo en detalles."""
    _, _, headers = _escenario(flask_app, api_auth, personas=0)
    cuerpo = {k: v for k, v in {**BASE, **cambio}.items() if v is not FALTA}
    error = assert_error(_post(client, headers, cuerpo), 400)
    assert campo in error["error"]["detalles"]


@pytest.mark.parametrize("args", [
    {"json": []},
    {"data": "{roto", "content_type": "application/json"},
    {"data": "texto", "content_type": "text/plain"},
])
def test_post_body_no_objeto_400(flask_app, client, api_auth, args):
    """Un body que no es un objeto JSON responde 400."""
    _, _, headers = _escenario(flask_app, api_auth, personas=0)
    error = assert_error(
        client.post("/api/requests", headers=headers, **args), 400)
    assert "cuerpo" in error["error"]["detalles"]


def test_post_personas_invalidas_juntas_400(flask_app, client, api_auth):
    """Inexistente, inactiva y de otro sector se informan en un solo 400."""
    sector_id, _, headers = _escenario(flask_app, api_auth, personas=0)
    inactiva = _persona(flask_app, sector_id, activo=False)
    ajena = _persona(flask_app, crear_sector(flask_app, f"Ajeno {next(SEQ)}"))
    error = assert_error(_post(client, headers, _cuerpo(
        _items(999999, inactiva, ajena))), 400)
    assert set(error["error"]["detalles"]) == {
        "items[0].persona_id", "items[1].persona_id", "items[2].persona_id"}


def test_post_residente_201_y_sector_inactivo_400(flask_app, client,
                                                   api_auth):
    """El Residente se acepta sin validar sector; sector inactivo, 400."""
    _, _, headers = _escenario(flask_app, api_auth, personas=0)
    otro_id = crear_sector(flask_app, f"Ajeno {next(SEQ)}")
    residentes = [_persona(flask_app, s, tipo="Residente")
                  for s in (None, otro_id)]
    assert _post(client, headers,
                 _cuerpo(_items(*residentes))).status_code == 201
    inactivo = crear_sector(flask_app, f"Inactivo {next(SEQ)}", activo=False)
    persona = _persona(flask_app, inactivo)
    assert_error(_post(client, _jefe(api_auth, inactivo),
                       _cuerpo(_items(persona))), 400)


def test_post_duplicado_409_y_todo_o_nada(flask_app, client, api_auth):
    """Otro Jefe del sector choca por fecha; un rango con choque no crea."""
    sector_id, ids, jefe_a = _escenario(flask_app, api_auth)
    jefe_b = _jefe(api_auth, sector_id)
    _pedido(client, jefe_a, ids)
    assert_error(_post(client, jefe_b, _cuerpo(_items(*ids))), 409)
    assert_error(_post(client, jefe_b,
                       _cuerpo(_items(*ids), 0, 6, "semanal")), 409)
    with flask_app.app_context():
        assert models.Request.query.filter_by(
            sector_id=sector_id).count() == 1


def test_post_clasifica_segun_cupo(flask_app, client, api_auth):
    """Regular hasta el cupo, menú guardado y sin retroactividad."""
    sector_id, _, headers = _escenario(flask_app, api_auth, personas=0,
                                       cupo=2)
    ids = [_persona(flask_app, sector_id, menu=m)
           for m in ("General", "Vegetariano", "Celiaco")]
    pedido_id = _pedido(client, headers, ids)
    esperado = [(ids[0], "Almuerzo", "Regular", "General"),
                (ids[1], "Almuerzo", "Regular", "Vegetariano"),
                (ids[2], "Almuerzo", "Excepcion", "Celiaco")]
    assert _condiciones(flask_app, pedido_id) == esperado
    sin_cupo = _post(client, headers,
                     _cuerpo(_items(ids[0], comida="Cena"), 1))
    assert sin_cupo.get_json()["items"][0]["items"][0][
        "condicion"] == "Excepcion"
    with flask_app.app_context():
        db.session.get(models.Staff, ids[0]).tipo_menu_id = \
            models.MenuType.query.filter_by(nombre="Celiaco").one().id
        models.Quota.query.filter_by(sector_id=sector_id).one().cantidad = 9
        db.session.commit()
    assert _condiciones(flask_app, pedido_id) == esperado


# --- Consulta ------------------------------------------------------------


def test_listado_scope_compartido(flask_app, client, api_auth):
    """Dos Jefes ven lo mismo; otro sector, Servicio y anónimos no."""
    sector_id, ids, jefe_a = _escenario(flask_app, api_auth)
    jefe_b = _jefe(api_auth, sector_id)
    pedido_id = _pedido(client, jefe_a, ids)
    otro_id = crear_sector(flask_app, f"Aparte {next(SEQ)}")
    listado = client.get("/api/requests", headers=jefe_b).get_json()
    assert [p["id"] for p in listado["items"]] == [pedido_id]
    assert client.get("/api/requests", headers=_jefe(
        api_auth, otro_id)).get_json()["total"] == 0
    assert client.get("/api/requests", headers=jefe_b,
                      query_string={"sector": otro_id}
                      ).get_json()["total"] == 1
    assert_error(client.get("/api/requests",
                            headers=api_auth(ALIMENTACION)), 403)
    assert_error(client.get("/api/requests"), 401)


def test_filtros_y_totales(flask_app, client, api_auth):
    """Los filtros combinan y los totales salen del menú guardado."""
    sector_id, _, headers = _escenario(flask_app, api_auth, personas=0,
                                       cupo=5)
    crear_cupo(flask_app, sector_id, "Cena", 5)
    almuerzo = _persona(flask_app, sector_id)
    cena = _persona(flask_app, sector_id, menu="Vegetariano")
    items = _items(almuerzo) + _items(cena, comida="Cena")
    assert _post(client, headers, _cuerpo(items)).status_code == 201

    def listar(**params):
        return client.get("/api/requests", headers=headers,
                          query_string=params).get_json()

    assert listar(fecha_inicio=_dia(-1), fecha_fin=_dia(1))["total"] == 1
    assert listar(fecha_inicio=_dia(1))["total"] == 0
    totales = listar(tipo_comida="Cena")["items"][0]["totales"]
    assert (totales["solicitadas"], totales["regulares"]) == (1, 1)
    assert [c["tipo_comida"] for c in totales["por_tipo_comida"]] == ["Cena"]
    with flask_app.app_context():
        db.session.get(models.Staff, almuerzo).tipo_menu_id = \
            models.MenuType.query.filter_by(nombre="Celiaco").one().id
        db.session.commit()
    totales = listar(tipo_comida="Almuerzo",
                     tipo_menu="General")["items"][0]["totales"]
    assert totales["solicitadas"] == 1
    assert [m["tipo_menu"] for m in totales["por_tipo_menu"]] == ["General"]


@pytest.mark.parametrize("params", [
    {"fecha_inicio": "no-es-fecha"},
    {"fecha_inicio": _dia(), "fecha_fin": _dia(-1)},
    {"tipo_comida": "Brunch"},
    {"tipo_menu": "Vegano"},
    {"estado": "Borrador"},
])
def test_filtros_invalidos_400(flask_app, client, api_auth, params):
    """Cada filtro inválido responde 400."""
    _, _, headers = _escenario(flask_app, api_auth, personas=0)
    assert_error(client.get("/api/requests", query_string=params,
                            headers=headers), 400)


def test_paginacion(flask_app, client, api_auth):
    """Forma paginada, tope de 25 y orden estable por fecha."""
    _, ids, headers = _escenario(flask_app, api_auth)
    assert _post(client, headers, _cuerpo(
        _items(*ids), 0, 25, "mensual")).status_code == 201
    p1 = client.get("/api/requests?page=1", headers=headers).get_json()
    p2 = client.get("/api/requests?page=2", headers=headers).get_json()
    assert (p1["total"], p1["pagina"], p1["paginas"], p1["por_pagina"],
            len(p1["items"])) == (26, 1, 2, 25, 25)
    assert (p2["pagina"], len(p2["items"])) == (2, 1)
    fechas = [p["fecha_pedido"] for p in p1["items"]]
    assert fechas == sorted(fechas, reverse=True)
    assert not {p["id"] for p in p1["items"]} & {p["id"] for p in p2["items"]}


def test_detalle_acceso_y_estados(flask_app, client, api_auth):
    """404, 403 de otro sector, 200 de otro Jefe; autorizadas null."""
    sector_id, ids, jefe_a = _escenario(flask_app, api_auth, cupo=5)
    pedido_id = _pedido(client, jefe_a, ids)
    url = f"/api/requests/{pedido_id}"
    assert_error(client.get("/api/requests/999999", headers=jefe_a), 404)
    ajeno = _jefe(api_auth, crear_sector(flask_app, f"Ajeno {next(SEQ)}"))
    assert_error(client.get(url, headers=ajeno), 403)
    pedido = client.get(url, headers=_jefe(api_auth, sector_id)).get_json()
    assert pedido["estado"] == "Confirmado"
    assert pedido["totales"]["autorizadas"] is None
    assert (pedido["items"][0]["autorizada"],
            pedido["items"][0]["condicion"]) == (None, "Regular")
    _estado(flask_app, pedido_id, "Rechazado")
    assert client.get(url, headers=jefe_a).get_json()["estado"] == "Rechazado"


def test_detalle_parcialmente_autorizado(flask_app, client, api_auth,
                                         make_user):
    """Las autorizadas van aparte y no alteran lo pedido."""
    _, ids, headers = _escenario(flask_app, api_auth, personas=2, cupo=5)
    pedido_id = _pedido(client, headers, ids)
    usuario_id = make_user(ALIMENTACION, email="parcial-a@t.com")
    with flask_app.app_context():
        pedido = db.session.get(models.Request, pedido_id)
        detalles = sorted(pedido.detalles, key=lambda d: d.id)
        auto = models.Authorization(pedido_id=pedido.id,
                                    usuario_id=usuario_id)
        db.session.add(auto)
        db.session.flush()
        for detalle, autorizada in zip(detalles, (True, False)):
            db.session.add(models.AuthorizationDetail(
                autorizacion_id=auto.id, pedido_detalle_id=detalle.id,
                autorizada=autorizada))
        pedido.estado_pedido_id = models.RequestState.query.filter_by(
            nombre="Autorizado").one().id
        db.session.commit()
    pedido = client.get(f"/api/requests/{pedido_id}",
                        headers=headers).get_json()
    assert pedido["estado"] == "Autorizado"
    assert (pedido["totales"]["solicitadas"],
            pedido["totales"]["autorizadas"]) == (2, 1)
    assert sorted(i["autorizada"] for i in pedido["items"]) == [False, True]
    assert all(i["condicion"] == "Regular" for i in pedido["items"])


# --- Modificación y baja -------------------------------------------------


def test_put_errores(flask_app, client, api_auth):
    """401, 403, 404, 400 de body y 409 por estado (antes que el 400)."""
    _, ids, headers = _escenario(flask_app, api_auth)
    pedido_id = _pedido(client, headers, ids)
    url = f"/api/requests/{pedido_id}"
    bueno = {"items": _items(*ids)}
    ajeno = _jefe(api_auth, crear_sector(flask_app, f"Ajeno {next(SEQ)}"))
    assert_error(client.put(url, json=bueno), 401)
    assert_error(client.put(url, json=bueno,
                            headers=api_auth(ALIMENTACION)), 403)
    assert_error(client.put(url, json=bueno, headers=ajeno), 403)
    assert_error(client.put("/api/requests/999999", json=bueno,
                            headers=headers), 404)
    for cuerpo, campo in [
        ({"items": _items(999999)}, "items[0].persona_id"),
        ({"fecha_inicio": _dia(), "fecha_fin": _dia(1),
          "items": _items(*ids)}, "fecha_fin"),
        ({"fecha_inicio": _dia(1), "fecha_fin": _dia(1),
          "items": _items(*ids)}, "fecha"),
    ]:
        error = assert_error(client.put(url, json=cuerpo, headers=headers),
                             400)
        assert campo in error["error"]["detalles"]
    for estado in ("Autorizado", "Rechazado"):
        _estado(flask_app, pedido_id, estado)
        assert_error(client.put(url, json={}, headers=headers), 409)


def test_put_actualiza_recalcula_y_conserva_menu(flask_app, client,
                                                 api_auth):
    """Otro Jefe modifica: cupo vigente, menú guardado y body de creación."""
    sector_id, ids, jefe_a = _escenario(flask_app, api_auth, personas=2,
                                        cupo=1)
    pedido_id = _pedido(client, jefe_a, ids)
    assert [c for _, _, c, _ in _condiciones(flask_app, pedido_id)] == [
        "Regular", "Excepcion"]
    nueva = _persona(flask_app, sector_id, menu="Celiaco")
    with flask_app.app_context():
        models.Quota.query.filter_by(sector_id=sector_id).one().cantidad = 5
        db.session.get(models.Staff, ids[0]).tipo_menu_id = \
            models.MenuType.query.filter_by(nombre="Vegetariano").one().id
        db.session.commit()
    jefe_b = _jefe(api_auth, sector_id)
    url = f"/api/requests/{pedido_id}"
    resp = client.put(url, json=_cuerpo(_items(*ids, nueva)), headers=jefe_b)
    assert resp.status_code == 200
    assert [(i["persona"]["id"], i["tipo_menu"]["nombre"], i["condicion"])
            for i in resp.get_json()["items"]] == [
        (ids[0], "General", "Regular"), (ids[1], "General", "Regular"),
        (nueva, "Celiaco", "Regular")]
    assert client.put(url, json={"items": _items(nueva)},
                      headers=jefe_b).status_code == 200


def test_delete(flask_app, client, api_auth):
    """Errores de acceso y estado; otro Jefe elimina con 204 sin huérfanos."""
    sector_id, ids, jefe_a = _escenario(flask_app, api_auth, personas=2)
    jefe_b = _jefe(api_auth, sector_id)
    pedido_id = _pedido(client, jefe_a, ids)
    otro_id = _pedido(client, jefe_a, ids, inicio=1)
    url = f"/api/requests/{pedido_id}"
    ajeno = _jefe(api_auth, crear_sector(flask_app, f"Ajeno {next(SEQ)}"))
    assert_error(client.delete(url), 401)
    assert_error(client.delete(url, headers=api_auth(ALIMENTACION)), 403)
    assert_error(client.delete(url, headers=ajeno), 403)
    assert_error(client.delete("/api/requests/999999", headers=jefe_a), 404)
    for estado in ("Autorizado", "Rechazado"):
        _estado(flask_app, pedido_id, estado)
        assert_error(client.delete(url, headers=jefe_a), 409)
    resp = client.delete(f"/api/requests/{otro_id}", headers=jefe_b)
    assert (resp.status_code, resp.get_data(as_text=True)) == (204, "")
    with flask_app.app_context():
        assert db.session.get(models.Request, otro_id) is None
        assert models.RequestDetail.query.filter_by(
            pedido_id=otro_id).count() == 0
        assert db.session.get(models.Request, pedido_id) is not None


def test_auditoria_escrituras(flask_app, client, api_auth):
    """POST, PUT y DELETE auditan con el usuario; lo rechazado no deja nada."""
    sector_id, ids, _ = _escenario(flask_app, api_auth)
    jefe_a = api_auth(JEFE, email="aud-a@t.com", sector_id=sector_id)
    jefe_b = api_auth(JEFE, email="aud-b@t.com", sector_id=sector_id)
    with flask_app.app_context():
        creador = models.User.find_by_email("aud-a@t.com").id
        modificador = models.User.find_by_email("aud-b@t.com").id
        antes = models.OperationHistory.query.count()
    cuerpo = _cuerpo(_items(*ids), 0, 1, "semanal")
    assert _post(client, jefe_a, cuerpo).status_code == 201
    with flask_app.app_context():
        pedidos = [p.id for p in models.Request.query.filter_by(
            sector_id=sector_id).order_by(models.Request.id)]
    assert [_auditoria(flask_app, p, "crear")[0] for p in pedidos] == [
        creador, creador]
    assert _post(client, jefe_b, cuerpo).status_code == 409
    with flask_app.app_context():
        assert models.OperationHistory.query.count() == antes + 2
    assert client.put(f"/api/requests/{pedidos[0]}",
                      json={"items": _items(*ids)},
                      headers=jefe_b).status_code == 200
    assert _auditoria(flask_app, pedidos[0], "actualizar")[0] == modificador
    assert client.delete(f"/api/requests/{pedidos[1]}",
                         headers=jefe_b).status_code == 204
    usuario, detalle = _auditoria(flask_app, pedidos[1], "eliminar")
    assert (usuario, detalle["sector_id"]) == (modificador, sector_id)


# --- Concurrencia real (solo PostgreSQL) -----------------------------------


@pytest.fixture
def app_pg(monkeypatch, tmp_path):
    """App contra una base PostgreSQL dedicada (TEST_DATABASE_URL)."""
    if "test" not in URL_PRUEBA.lower():
        pytest.skip("Definir TEST_DATABASE_URL con una base PostgreSQL "
                    "dedicada ('test' en el nombre): se borran sus tablas.")
    monkeypatch.setenv("SECRET_KEY", "clave-solo-para-tests")
    monkeypatch.setenv("DATABASE_URL", URL_PRUEBA)
    monkeypatch.chdir(tmp_path)
    app = create_app(env="development")
    with app.app_context():
        db.create_all()
        run_seeds()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def _usuario_pg(app, sector_id, rol=JEFE):
    """Crea un usuario y devuelve sus headers con token."""
    n = next(SEQ)
    with app.app_context():
        models.User.create(
            email=f"u{n}@t.com", nombre="Test", apellido=rol, dni=str(n),
            password=PASSWORD, sector_id=sector_id,
            rol_id=models.Role.query.filter_by(nombre=rol).one().id)
    return {"Authorization": "Bearer " + obtener_token(
        app.test_client(), f"u{n}@t.com")}


def _en_paralelo(app, *llamadas):
    """Dispara a la vez cada (método, url, body, headers); devuelve códigos."""
    barrera = threading.Barrier(len(llamadas))

    def llamar(metodo, url, cuerpo, headers):
        cliente = app.test_client()
        barrera.wait()
        return getattr(cliente, metodo)(
            url, json=cuerpo, headers=headers).status_code

    with ThreadPoolExecutor(max_workers=len(llamadas)) as pool:
        futuros = [pool.submit(llamar, *llamada) for llamada in llamadas]
        return [futuro.result() for futuro in futuros]


def test_autorizacion_gana_a_put_concurrente(app_pg):
    """Con una autorización concurrente el PUT termina en 409, nunca 500."""
    sector_id = crear_sector(app_pg, "Sector carrera")
    persona_id = _persona(app_pg, sector_id)
    jefe = _usuario_pg(app_pg, sector_id)
    alimentacion = _usuario_pg(app_pg, None, ALIMENTACION)
    pedido_id = _pedido(app_pg.test_client(), jefe, [persona_id])
    with app_pg.app_context():
        detalles = [d.id for d in db.session.get(
            models.Request, pedido_id).detalles]
    autorizar = {"solicitudes": [
        {"detalle_id": d, "autorizada": True} for d in detalles]}
    auth, put = _en_paralelo(
        app_pg,
        ("put", f"/api/authorizations/{pedido_id}", autorizar, alimentacion),
        ("put", f"/api/requests/{pedido_id}",
         {"items": _items(persona_id)}, jefe))
    assert 500 not in (auth, put)
    assert (auth == 200) if put == 409 else (put == 200
                                              and auth in (400, 404, 409))
    with app_pg.app_context():
        estado = db.session.get(models.Request,
                                pedido_id).estado_pedido.nombre
    assert estado == ("Autorizado" if put == 409 else "Confirmado")


def test_solo_un_post_gana_misma_fecha(app_pg):
    """Dos POST simultáneos del mismo sector y fecha: un 201 y un 409."""
    sector_id = crear_sector(app_pg, "Sector doble")
    cuerpo = _cuerpo(_items(_persona(app_pg, sector_id)))
    estados = _en_paralelo(app_pg, *[
        ("post", "/api/requests", cuerpo, _usuario_pg(app_pg, sector_id))
        for _ in range(2)])
    assert sorted(estados) == [201, 409]
    with app_pg.app_context():
        assert models.Request.query.filter_by(
            sector_id=sector_id).count() == 1