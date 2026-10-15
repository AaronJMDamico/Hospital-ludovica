"""Pruebas de POST /api/deliveries."""
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from app.database.models import Delivery
from app.database.seeds import run_seeds
from src.web import create_app
from tests.api.api_helpers import obtener_token
from tests.constantes import PASSWORD

from datetime import date

from app.database.models import (
    Authorization,
    AuthorizationDetail,
    DeliveryDetail,
    FoodType,
    MenuType,
    Request,
    RequestCondition,
    RequestDetail,
    RequestState,
    Role,
    Sector,
    Staff,
    StaffType,
    User,
)
from app.extensions import db

from tests.api.api_helpers import api_auth  # noqa: F401  (fixture)
from tests.api.api_helpers import ahora_utc


def _obtener(modelo, **filtros):
    """Devuelve la fila que cumple ``filtros`` o la crea."""
    fila = db.session.scalars(db.select(modelo).filter_by(**filtros)).first()
    if fila is None:
        fila = modelo(**filtros)
        db.session.add(fila)
        db.session.flush()
    return fila


def _crear_pedido(dnis, comida="Almuerzo", menu="General", estado="Autorizado",
                  autorizada=True, sector="Quirofano"):
    """Crea un pedido de hoy con una solicitud nominada por DNI.

    Devuelve los ids de las personas, en el mismo orden que ``dnis``.
    """
    sector_obj = _obtener(Sector, nombre=sector)
    tipo_personal = _obtener(StaffType, nombre="Personal Fijo")
    menu_obj = _obtener(MenuType, nombre=menu)
    comida_obj = _obtener(FoodType, nombre=comida)
    estado_obj = _obtener(RequestState, nombre=estado)
    condicion = _obtener(RequestCondition, nombre="Regular")
    rol = _obtener(Role, nombre="Servicio de Alimentacion")
    email = "alimentacion-test@test.com"
    usuario = User.find_by_email(email)
    if usuario is None:
        usuario = User.create(email=email, nombre="Op", apellido="Test",
                              dni="99000001", password="x", rol_id=rol.id)

    pedido = Request(fecha=date.today(), sector_id=sector_obj.id,
                     estado_pedido_id=estado_obj.id, creado_por_id=usuario.id)
    db.session.add(pedido)
    db.session.flush()
    autorizacion = Authorization(pedido_id=pedido.id, usuario_id=usuario.id)
    db.session.add(autorizacion)
    db.session.flush()

    persona_ids = []
    for dni in dnis:
        persona = _obtener(
            Staff, dni=dni, nombre="Ana", apellido="Pérez",
            tipo_personal_id=tipo_personal.id, tipo_menu_id=menu_obj.id,
            sector_id=sector_obj.id)
        detalle = RequestDetail(
            pedido_id=pedido.id, tipo_comida_id=comida_obj.id,
            persona_id=persona.id, tipo_menu_id=menu_obj.id,
            condicion_id=condicion.id)
        db.session.add(detalle)
        db.session.flush()
        db.session.add(AuthorizationDetail(
            autorizacion_id=autorizacion.id, pedido_detalle_id=detalle.id,
            autorizada=autorizada))
        persona_ids.append(persona.id)
    db.session.commit()
    return persona_ids


def _id(flask_app, modelo, nombre):
    """Id de un registro de catálogo por nombre."""
    with flask_app.app_context():
        return db.session.scalars(db.select(modelo).filter_by(nombre=nombre)).one().id


def _cuerpo(flask_app, persona_ids, responsable_id=None, comida="Almuerzo",
            menu="General"):
    """Arma un body válido para el POST."""
    return {
        "persona_ids": persona_ids,
        "tipo_comida_id": _id(flask_app, FoodType, comida),
        "tipo_menu_id": _id(flask_app, MenuType, menu),
        "responsable_id": responsable_id or persona_ids[0],
    }


def _contar_entregados(flask_app):
    """Cantidad de comidas entregadas registradas."""
    with flask_app.app_context():
        return db.session.scalar(db.select(db.func.count(DeliveryDetail.id)))


def _total_listado(client, headers, query=""):
    """Total de entregas del listado, con query opcional (para línea base)."""
    return client.get(f"/api/deliveries{query}",
                      headers=headers).get_json()["total"]


def _preparar(flask_app, dnis, **kwargs):
    """Crea el pedido dentro de un contexto de aplicación."""
    with flask_app.app_context():
        return _crear_pedido(dnis, **kwargs)


# ------------------------------ Acceso y validación ------------------------------

def test_registrar_sin_token_devuelve_401(client):
    assert client.post("/api/deliveries", json={}).status_code == 401


def test_servicio_de_alimentacion_no_puede_registrar_entregas(client, api_auth):
    headers = api_auth("Servicio de Alimentacion")
    assert client.post("/api/deliveries", json={}, headers=headers).status_code == 403


def test_un_jefe_de_servicio_no_puede_registrar_entregas(client, api_auth):
    headers = api_auth("Jefe de Servicio")
    assert client.post("/api/deliveries", json={}, headers=headers).status_code == 403


def test_registrar_sin_body_json_devuelve_400(client, api_auth):
    headers = api_auth("Sector Comedor")
    assert client.post("/api/deliveries", headers=headers).status_code == 400


def test_registrar_con_lista_de_personas_vacia_devuelve_400(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    cuerpo = _cuerpo(flask_app, [1])
    cuerpo["persona_ids"] = []
    assert client.post("/api/deliveries", json=cuerpo, headers=headers).status_code == 400


def test_registrar_con_personas_repetidas_devuelve_400(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    cuerpo = _cuerpo(flask_app, [1, 1])
    assert client.post("/api/deliveries", json=cuerpo, headers=headers).status_code == 400


def test_registrar_con_responsable_inexistente_devuelve_400(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222"])
    cuerpo = _cuerpo(flask_app, ids, responsable_id=99999)
    respuesta = client.post("/api/deliveries", json=cuerpo, headers=headers)
    assert respuesta.status_code == 400
    assert "responsable_id" in respuesta.get_json()["error"]["detalles"]


# ---------------------------------- Casos felices ----------------------------------

def test_registrar_una_entrega_devuelve_201_con_usuario_y_hora_del_servidor(
        client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222"])
    respuesta = client.post("/api/deliveries", json=_cuerpo(flask_app, ids),
                            headers=headers)
    assert respuesta.status_code == 201
    cuerpo = respuesta.get_json()
    assert cuerpo["total"] == 1
    assert cuerpo["usuario"]["apellido"] == "Sector Comedor"
    assert cuerpo["responsable"]["id"] == ids[0]
    assert cuerpo["fecha_hora"].endswith("Z")


def test_registrar_varias_personas_en_una_misma_operacion(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    base = _contar_entregados(flask_app)
    ids = _preparar(flask_app, ["30111222", "30111223", "30111224"])
    respuesta = client.post("/api/deliveries", json=_cuerpo(flask_app, ids),
                            headers=headers)
    assert respuesta.status_code == 201
    assert respuesta.get_json()["total"] == 3
    assert _contar_entregados(flask_app) == base + 3


def test_el_cliente_no_puede_fijar_fecha_ni_usuario(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222"])
    cuerpo = _cuerpo(flask_app, ids)
    cuerpo.update({"fecha_hora": "2000-01-01T00:00:00Z", "usuario_id": 999})
    respuesta = client.post("/api/deliveries", json=cuerpo, headers=headers)
    assert respuesta.status_code == 201
    datos = respuesta.get_json()
    assert not datos["fecha_hora"].startswith("2000")
    assert datos["usuario"]["id"] != 999


# ------------------------------- Autorización vigente -------------------------------

def test_persona_sin_autorizacion_devuelve_400(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    base = _contar_entregados(flask_app)
    ids = _preparar(flask_app, ["30111222"], estado="Confirmado")
    respuesta = client.post("/api/deliveries", json=_cuerpo(flask_app, ids),
                            headers=headers)
    assert respuesta.status_code == 400
    assert respuesta.get_json()["error"]["detalles"]["persona_ids"] == ids
    assert _contar_entregados(flask_app) == base


def test_solicitud_no_autorizada_devuelve_400(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222"], autorizada=False)
    respuesta = client.post("/api/deliveries", json=_cuerpo(flask_app, ids),
                            headers=headers)
    assert respuesta.status_code == 400


def test_pedido_rechazado_devuelve_400(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222"], estado="Rechazado")
    respuesta = client.post("/api/deliveries", json=_cuerpo(flask_app, ids),
                            headers=headers)
    assert respuesta.status_code == 400


def test_otra_comida_no_autorizada_devuelve_400(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222"], comida="Almuerzo")
    cuerpo = _cuerpo(flask_app, ids, comida="Cena")
    assert client.post("/api/deliveries", json=cuerpo, headers=headers).status_code == 400


def test_menu_distinto_al_autorizado_devuelve_400(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222"], menu="Celiaco")
    cuerpo = _cuerpo(flask_app, ids, menu="General")
    assert client.post("/api/deliveries", json=cuerpo, headers=headers).status_code == 400


# ------------------------------------ Duplicados ------------------------------------

def test_entregar_dos_veces_la_misma_comida_devuelve_409(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    base = _contar_entregados(flask_app)
    ids = _preparar(flask_app, ["30111222"])
    cuerpo = _cuerpo(flask_app, ids)
    assert client.post("/api/deliveries", json=cuerpo, headers=headers).status_code == 201
    segunda = client.post("/api/deliveries", json=cuerpo, headers=headers)
    assert segunda.status_code == 409
    assert _contar_entregados(flask_app) == base + 1


def test_si_una_persona_ya_retiro_no_se_registra_ninguna(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    base = _contar_entregados(flask_app)
    ids = _preparar(flask_app, ["30111222", "30111223"])
    primera = _cuerpo(flask_app, [ids[0]])
    assert client.post("/api/deliveries", json=primera, headers=headers).status_code == 201
    ambas = _cuerpo(flask_app, ids)
    respuesta = client.post("/api/deliveries", json=ambas, headers=headers)
    assert respuesta.status_code == 409
    assert respuesta.get_json()["error"]["detalles"]["persona_ids"] == [ids[0]]
    assert _contar_entregados(flask_app) == base + 1

# ----------------------------- GET /api/deliveries -----------------------------

def _entregar(client, headers, flask_app, dnis, **kwargs):
    """Crea un pedido autorizado y registra su entrega; devuelve el JSON."""
    ids = _preparar(flask_app, dnis, **kwargs)
    cuerpo = _cuerpo(flask_app, ids, comida=kwargs.get("comida", "Almuerzo"),
                     menu=kwargs.get("menu", "General"))
    respuesta = client.post("/api/deliveries", json=cuerpo, headers=headers)
    assert respuesta.status_code == 201
    return respuesta.get_json()


def test_listar_entregas_sin_token_devuelve_401(client):
    assert client.get("/api/deliveries").status_code == 401


def test_un_jefe_de_servicio_no_puede_listar_entregas(client, api_auth):
    headers = api_auth("Jefe de Servicio")
    assert client.get("/api/deliveries", headers=headers).status_code == 403


def test_listar_entregas_sin_entregas_devuelve_lista_vacia(client, api_auth):
    headers = api_auth("Sector Comedor")
    # Con seeds demo siempre hay entregas: se filtra una fecha sin datos.
    respuesta = client.get("/api/deliveries?fecha=2000-01-01", headers=headers)
    assert respuesta.status_code == 200
    assert respuesta.get_json()["items"] == []
    assert respuesta.get_json()["total"] == 0


def test_listar_entregas_devuelve_responsable_usuario_y_personas(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    base = _total_listado(client, headers)
    creada = _entregar(client, headers, flask_app, ["30111222", "30111223"])
    respuesta = client.get("/api/deliveries", headers=headers)
    assert respuesta.status_code == 200
    cuerpo = respuesta.get_json()
    assert cuerpo["total"] == base + 1
    item = next(i for i in cuerpo["items"] if i["id"] == creada["id"])
    assert item["total"] == 2
    assert item["responsable"]["dni"] == "30111222"
    assert item["usuario"]["apellido"] == "Sector Comedor"


def test_servicio_de_alimentacion_puede_listar_entregas(client, flask_app, api_auth):
    comedor = api_auth("Sector Comedor")
    base = _total_listado(client, comedor)
    _entregar(client, comedor, flask_app, ["30111222"])
    headers = api_auth("Servicio de Alimentacion")
    respuesta = client.get("/api/deliveries", headers=headers)
    assert respuesta.status_code == 200
    assert respuesta.get_json()["total"] == base + 1


def test_listar_entregas_con_fecha_invalida_devuelve_400(client, api_auth):
    headers = api_auth("Sector Comedor")
    assert client.get("/api/deliveries?fecha=hoy", headers=headers).status_code == 400


def test_listar_entregas_con_sector_no_numerico_devuelve_400(client, api_auth):
    headers = api_auth("Sector Comedor")
    assert client.get("/api/deliveries?sector_id=abc", headers=headers).status_code == 400


def test_filtrar_entregas_por_fecha(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    _entregar(client, headers, flask_app, ["30111222"])
    hoy = ahora_utc().date().isoformat()
    incluida = client.get(f"/api/deliveries?fecha={hoy}", headers=headers)
    excluida = client.get("/api/deliveries?fecha=2000-01-01", headers=headers)
    assert incluida.get_json()["total"] == 1
    assert excluida.get_json()["total"] == 0


def test_filtrar_entregas_por_sector(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    sector_id = _id(flask_app, Sector, "Rayos")
    base = _total_listado(client, headers, query=f"?sector_id={sector_id}")
    _entregar(client, headers, flask_app, ["30111222"], sector="Quirofano")
    _entregar(client, headers, flask_app, ["30111223"], sector="Rayos")
    respuesta = client.get(f"/api/deliveries?sector_id={sector_id}", headers=headers)
    cuerpo = respuesta.get_json()
    assert cuerpo["total"] == base + 1
    assert "30111223" in [p["persona"]["dni"]
                          for entrega in cuerpo["items"]
                          for p in entrega["items"]]


def test_filtrar_entregas_por_tipo_de_comida(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    _entregar(client, headers, flask_app, ["30111222"], comida="Almuerzo",
              sector="Quirofano")
    _entregar(client, headers, flask_app, ["30111223"], comida="Cena",
              sector="Rayos")
    cena_id = _id(flask_app, FoodType, "Cena")
    respuesta = client.get(f"/api/deliveries?tipo_comida_id={cena_id}", headers=headers)
    cuerpo = respuesta.get_json()
    assert cuerpo["total"] == 1
    assert cuerpo["items"][0]["items"][0]["tipo_comida"]["nombre"] == "Cena"


def test_las_entregas_se_listan_de_la_mas_reciente_a_la_mas_vieja(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    primera = _entregar(client, headers, flask_app, ["30111222"], sector="Quirofano")
    segunda = _entregar(client, headers, flask_app, ["30111223"], sector="Rayos")
    ids = [e["id"] for e in client.get("/api/deliveries", headers=headers).get_json()["items"]]
    # Las recién creadas (fecha del servidor) van primero, delante del seed demo.
    assert ids[:2] == [segunda["id"], primera["id"]]


# --------------------------- GET /api/deliveries/<id> ---------------------------

def test_detalle_de_entrega_devuelve_200(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    creada = _entregar(client, headers, flask_app, ["30111222"])
    respuesta = client.get(f"/api/deliveries/{creada['id']}", headers=headers)
    assert respuesta.status_code == 200
    cuerpo = respuesta.get_json()
    assert cuerpo["id"] == creada["id"]
    assert cuerpo["total"] == 1
    assert cuerpo["items"][0]["tipo_comida"]["nombre"] == "Almuerzo"


def test_detalle_de_entrega_inexistente_devuelve_404(client, api_auth):
    headers = api_auth("Sector Comedor")
    assert client.get("/api/deliveries/99999", headers=headers).status_code == 404


def test_servicio_de_alimentacion_puede_ver_el_detalle_de_una_entrega(client, flask_app, api_auth):
    comedor = api_auth("Sector Comedor")
    creada = _entregar(client, comedor, flask_app, ["30111222"])
    headers = api_auth("Servicio de Alimentacion")
    assert client.get(f"/api/deliveries/{creada['id']}", headers=headers).status_code == 200


def test_un_jefe_de_servicio_no_puede_ver_el_detalle_de_una_entrega(client, api_auth):
    headers = api_auth("Jefe de Servicio")
    assert client.get("/api/deliveries/1", headers=headers).status_code == 403

# ------------------- Auditoría y concurrencia (simulada, SQLite) -------------------

def _ocultar_entregas(monkeypatch):
    """Hace que el chequeo previo del servicio no vea las entregas ya hechas.

    Simula la carrera: dos requests pasan el chequeo a la vez y el segundo
    choca recién contra la restricción única al insertar.
    """
    from app.services.api import deliveries as servicio
    original = servicio._comidas_autorizadas

    def sin_ver_entregas(*args, **kwargs):
        return [
            SimpleNamespace(id=d.id, entrega_detalle=None,
                            pedido_detalle=d.pedido_detalle)
            for d in original(*args, **kwargs)
        ]

    monkeypatch.setattr(servicio, "_comidas_autorizadas", sin_ver_entregas)


def _contar(flask_app, modelo):
    """Cantidad de filas de ``modelo``."""
    with flask_app.app_context():
        return db.session.scalar(db.select(db.func.count(modelo.id)))


def test_carrera_en_la_restriccion_unica_devuelve_409(
        client, flask_app, api_auth, monkeypatch):
    headers = api_auth("Sector Comedor")
    base_detalles = _contar(flask_app, DeliveryDetail)
    base_entregas = _contar(flask_app, Delivery)
    ids = _preparar(flask_app, ["30111222"])
    cuerpo = _cuerpo(flask_app, ids)
    assert client.post("/api/deliveries", json=cuerpo, headers=headers).status_code == 201

    _ocultar_entregas(monkeypatch)
    respuesta = client.post("/api/deliveries", json=cuerpo, headers=headers)

    assert respuesta.status_code == 409
    assert respuesta.get_json()["error"]["codigo"] == 409
    assert _contar(flask_app, DeliveryDetail) == base_detalles + 1
    assert _contar(flask_app, Delivery) == base_entregas + 1  # la entrega fallida no quedó guardada


def test_la_carrera_no_registra_a_ninguna_persona(
        client, flask_app, api_auth, monkeypatch):
    headers = api_auth("Sector Comedor")
    _contar_antes = _contar(flask_app, DeliveryDetail)
    _contar_entregas_antes = _contar(flask_app, Delivery)
    ids = _preparar(flask_app, ["30111222", "30111223"])
    assert client.post("/api/deliveries", json=_cuerpo(flask_app, [ids[0]]),
                       headers=headers).status_code == 201

    _ocultar_entregas(monkeypatch)
    respuesta = client.post("/api/deliveries", json=_cuerpo(flask_app, ids),
                            headers=headers)

    assert respuesta.status_code == 409
    assert _contar(flask_app, DeliveryDetail) == _contar_antes + 1  # la segunda persona tampoco se guardó
    assert _contar(flask_app, Delivery) == _contar_entregas_antes + 1


def test_despues_de_un_conflicto_se_puede_seguir_registrando(
        client, flask_app, api_auth, monkeypatch):
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222", "30111223"])
    assert client.post("/api/deliveries", json=_cuerpo(flask_app, [ids[0]]),
                       headers=headers).status_code == 201

    _ocultar_entregas(monkeypatch)
    assert client.post("/api/deliveries", json=_cuerpo(flask_app, [ids[0]]),
                       headers=headers).status_code == 409
    monkeypatch.undo()

    otra = client.post("/api/deliveries", json=_cuerpo(flask_app, [ids[1]]),
                       headers=headers)
    assert otra.status_code == 201


def test_la_auditoria_deja_registro_de_entregas_y_conflictos(
        client, flask_app, api_auth, monkeypatch, caplog):
    flask_app.logger.setLevel(logging.INFO)
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222"])
    cuerpo = _cuerpo(flask_app, ids)

    with caplog.at_level(logging.INFO):
        creada = client.post("/api/deliveries", json=cuerpo, headers=headers)
        assert "Entrega registrada" in caplog.text
        assert f"entrega_id={creada.get_json()['id']}" in caplog.text

        caplog.clear()
        client.post("/api/deliveries", json=cuerpo, headers=headers)
        assert "Entrega duplicada rechazada" in caplog.text

        caplog.clear()
        _ocultar_entregas(monkeypatch)
        client.post("/api/deliveries", json=cuerpo, headers=headers)
        assert "Entrega duplicada por concurrencia" in caplog.text


def test_la_entrega_guarda_usuario_y_hora_del_servidor(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    ids = _preparar(flask_app, ["30111222"])
    antes = ahora_utc()
    respuesta = client.post("/api/deliveries", json=_cuerpo(flask_app, ids),
                            headers=headers)
    with flask_app.app_context():
        entrega = db.session.get(Delivery, respuesta.get_json()["id"])
        assert entrega.usuario.apellido == "Sector Comedor"
        assert entrega.fecha_hora >= antes


# ----------------- Concurrencia real (PostgreSQL, opcional) -----------------

URL_PRUEBA = os.environ.get("TEST_DATABASE_URL", "")


@pytest.mark.skipif(
    "test" not in URL_PRUEBA.lower(),
    reason="Definir TEST_DATABASE_URL con una base PostgreSQL dedicada "
           "(el nombre debe contener 'test': se borran todas sus tablas).")
def test_solo_una_entrega_gana_cuando_llegan_pedidos_simultaneos(
        monkeypatch, tmp_path):
    monkeypatch.setenv("SECRET_KEY", "clave-solo-para-tests")
    monkeypatch.setenv("DATABASE_URL", URL_PRUEBA)
    app = create_app(
        env="development",
        test_config={"TESTING": True, "WTF_CSRF_ENABLED": False,
                     "SESSION_FILE_DIR": str(tmp_path / "sessions")},
    )
    cantidad = 8
    try:
        with app.app_context():
            db.create_all()
            run_seeds()
            rol = Role.query.filter_by(nombre="Sector Comedor").one()
            User.create(email="comedor-concurrencia@test.com", nombre="Test",
                        apellido="Comedor", dni="88000001", password=PASSWORD,
                        rol_id=rol.id)
            ids = _crear_pedido(["30111222"])
        token = obtener_token(app.test_client(), "comedor-concurrencia@test.com")
        headers = {"Authorization": f"Bearer {token}"}
        cuerpo = _cuerpo(app, ids)

        barrera = threading.Barrier(cantidad)

        def registrar():
            cliente = app.test_client()
            barrera.wait()  # todos disparan a la vez
            return cliente.post("/api/deliveries", json=cuerpo,
                                headers=headers).status_code

        with ThreadPoolExecutor(max_workers=cantidad) as pool:
            estados = [f.result() for f in [pool.submit(registrar)
                                            for _ in range(cantidad)]]

        assert sorted(estados) == [201] + [409] * (cantidad - 1)
        assert _contar(app, DeliveryDetail) == 1
        assert _contar(app, Delivery) == 1
    finally:
        with app.app_context():
            db.session.remove()
            db.drop_all()