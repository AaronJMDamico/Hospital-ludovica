"""Tests de la API de autorización de pedidos (issue 15).

Los pedidos se crean directo por modelos, sin depender de los
endpoints de pedidos.
"""
from datetime import date, timedelta

import pytest

from app.database import models
from app.database.seeds import ADMIN_EMAIL
from app.extensions import db
from tests.api.api_helpers import api_auth, assert_error, crear_sector  # noqa: F401

ROL_ALIMENTACION = "Servicio de Alimentacion"
HOY = date.today()
LINEAS = [
    ("20000001", "Almuerzo", "General"),
    ("20000002", "Almuerzo", "Vegetariano"),
    ("20000003", "Cena", "General"),
]


# --- Helpers ---------------------------------------------------------------

def _persona(dni):
    """Devuelve la persona con ese DNI, creándola (Residente) si no existe."""
    persona = models.Staff.query.filter_by(dni=dni).first()
    if persona is None:
        residente = models.StaffType.query.filter_by(nombre="Residente").one()
        general = models.MenuType.query.filter_by(nombre="General").one()
        persona = models.Staff(
            dni=dni, nombre=f"Nombre{dni}", apellido=f"Apellido{dni}",
            tipo_personal_id=residente.id, tipo_menu_id=general.id,
        )
        db.session.add(persona)
        db.session.flush()
    return persona


def crear_pedido(app, lineas=LINEAS, fecha=HOY, sector="Alimentacion"):
    """Crea un pedido Confirmado; devuelve ``(pedido_id, [detalle_ids])``."""
    with app.app_context():
        sector_ = models.Sector.query.filter_by(nombre=sector).one()
        creador = models.User.find_by_email(ADMIN_EMAIL)
        confirmado = models.RequestState.query.filter_by(
            nombre="Confirmado").one()
        regular = models.RequestCondition.query.filter_by(
            nombre="Regular").one()
        pedido = models.Request(
            fecha=fecha, sector_id=sector_.id,
            estado_pedido_id=confirmado.id, creado_por_id=creador.id,
        )
        db.session.add(pedido)
        db.session.flush()
        detalles = []
        for dni, comida, menu in lineas:
            detalle = models.RequestDetail(
                pedido_id=pedido.id,
                tipo_comida_id=models.FoodType.query.filter_by(
                    nombre=comida).one().id,
                persona_id=_persona(dni).id,
                tipo_menu_id=models.MenuType.query.filter_by(
                    nombre=menu).one().id,
                condicion_id=regular.id,
            )
            db.session.add(detalle)
            db.session.flush()
            detalles.append(detalle.id)
        db.session.commit()
        return pedido.id, detalles


def id_catalogo(app, modelo, nombre):
    """Devuelve el id de un registro de catálogo por nombre."""
    with app.app_context():
        return modelo.query.filter_by(nombre=nombre).one().id


def cuerpo(ids, autorizadas=()):
    """Arma el body del PUT: autoriza los ids de ``autorizadas``, el resto no."""
    return {"solicitudes": [
        {"detalle_id": i, "autorizada": i in autorizadas} for i in ids
    ]}


def contar_auditoria(app):
    """Cantidad de registros de auditoría."""
    with app.app_context():
        return models.OperationHistory.query.count()


def snapshot_pedido(app, pedido_id):
    """Foto de la solicitud original, para verificar que no cambia."""
    with app.app_context():
        pedido = db.session.get(models.Request, pedido_id)
        return (
            pedido.fecha, pedido.sector_id, pedido.creado_por_id,
            sorted(
                (d.id, d.persona_id, d.tipo_comida_id,
                 d.tipo_menu_id, d.condicion_id)
                for d in pedido.detalles
            ),
        )


# --- Acceso ----------------------------------------------------------------

RUTAS = [
    ("GET", "/api/authorizations"),
    ("GET", "/api/authorizations/1"),
    ("PUT", "/api/authorizations/1"),
    ("POST", "/api/authorizations/1/reject"),
]


@pytest.mark.parametrize("metodo,ruta", RUTAS)
def test_sin_token_devuelve_401(client, metodo, ruta):
    assert_error(client.open(ruta, method=metodo), 401)


@pytest.mark.parametrize("rol", ["Jefe de Servicio", "Sector Comedor"])
@pytest.mark.parametrize("metodo,ruta", RUTAS)
def test_roles_sin_permiso_reciben_403(flask_app, api_auth, rol, metodo, ruta):
    sector_id = crear_sector(
        flask_app, nombre="Sector acceso") if rol == "Jefe de Servicio" else None
    headers = api_auth(rol, sector_id=sector_id)
    resp = flask_app.test_client().open(ruta, method=metodo, headers=headers, json={})
    assert_error(resp, 403)


# --- Consulta (15.1) -------------------------------------------------------

def test_listar_devuelve_pedidos_con_totales_pedidos(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    base = client.get("/api/authorizations",
                      headers=headers).get_json()["total"]
    pedido_id, _ = crear_pedido(flask_app)
    resp = client.get("/api/authorizations", headers=headers)
    assert resp.status_code == 200
    cuerpo_resp = resp.get_json()
    assert cuerpo_resp["total"] == base + 1
    item = next(i for i in cuerpo_resp["items"] if i["id"] == pedido_id)
    assert item["estado"] == "Confirmado"
    assert item["totales"]["pedidas"] == 3
    assert item["totales"]["autorizadas"] is None


def test_listar_filtra_por_estado(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    pendiente, _ = crear_pedido(flask_app, fecha=HOY)
    otro, detalles = crear_pedido(flask_app, fecha=HOY - timedelta(days=1))
    client.put(f"/api/authorizations/{otro}",
               json=cuerpo(detalles, detalles), headers=headers)
    resp = client.get("/api/authorizations?estado=autorizado", headers=headers)
    ids = [i["id"] for i in resp.get_json()["items"]]
    assert otro in ids and pendiente not in ids
    resp = client.get("/api/authorizations?estado=confirmado", headers=headers)
    ids = [i["id"] for i in resp.get_json()["items"]]
    assert pendiente in ids and otro not in ids


def test_listar_filtra_por_rango_de_fechas(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    crear_pedido(flask_app, fecha=HOY - timedelta(days=10))
    reciente, _ = crear_pedido(flask_app, fecha=HOY)
    desde = (HOY - timedelta(days=2)).isoformat()
    resp = client.get(
        f"/api/authorizations?fecha_desde={desde}", headers=headers)
    ids = [i["id"] for i in resp.get_json()["items"]]
    assert reciente in ids
    assert all(i["fecha"] >= desde for i in resp.get_json()["items"])


def test_listar_filtra_por_tipo_de_comida(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    cena_id = id_catalogo(flask_app, models.FoodType, "Cena")
    base = client.get(
        f"/api/authorizations?tipo_comida_id={cena_id}",
        headers=headers).get_json()["total"]
    crear_pedido(flask_app, lineas=[
                 ("20000001", "Almuerzo", "General")], fecha=HOY)
    con_cena, _ = crear_pedido(
        flask_app, lineas=[("20000002", "Cena", "General")], fecha=HOY - timedelta(days=1)
    )
    resp = client.get(
        f"/api/authorizations?tipo_comida_id={cena_id}", headers=headers)
    cuerpo = resp.get_json()
    assert cuerpo["total"] == base + 1
    assert con_cena in [i["id"] for i in cuerpo["items"]]


def test_listar_agrupado_por_fecha_devuelve_solo_fechas_con_pedidos(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    crear_pedido(flask_app, fecha=HOY)
    crear_pedido(flask_app, fecha=HOY - timedelta(days=3))
    resp = client.get("/api/authorizations?agrupar=fecha", headers=headers)
    items = resp.get_json()["items"]
    fechas = [i["fecha"] for i in items]
    assert HOY.isoformat() in fechas
    assert (HOY - timedelta(days=3)).isoformat() in fechas
    fila_hoy = next(i for i in items if i["fecha"] == HOY.isoformat())
    assert fila_hoy["pedidos"] >= 1 and fila_hoy["confirmado"] >= 1


def test_listar_pagina_los_resultados(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    base = client.get("/api/authorizations",
                      headers=headers).get_json()["total"]
    for dias in range(3):
        crear_pedido(flask_app, fecha=HOY - timedelta(days=dias))
    resp = client.get("/api/authorizations?por_pagina=2", headers=headers)
    datos = resp.get_json()
    assert len(datos["items"]) == 2
    assert datos["total"] == base + 3
    assert datos["paginas"] == -(-(base + 3) // 2)


@pytest.mark.parametrize("query", [
    "estado=otro", "fecha_desde=ayer", "por_pagina=100", "sector_id=abc",
    "agrupar=sector", "fecha_desde=2026-02-01&fecha_hasta=2026-01-01",
])
def test_listar_con_filtros_invalidos_devuelve_400(client, api_auth, query):
    resp = client.get(
        f"/api/authorizations?{query}", headers=api_auth(ROL_ALIMENTACION))
    assert_error(resp, 400)


def test_detalle_devuelve_solicitudes_pendientes(flask_app, client, api_auth):
    pedido_id, detalles = crear_pedido(flask_app)
    resp = client.get(
        f"/api/authorizations/{pedido_id}", headers=api_auth(ROL_ALIMENTACION))
    assert resp.status_code == 200
    datos = resp.get_json()
    assert datos["resolucion"] is None
    assert {s["detalle_id"] for s in datos["solicitudes"]} == set(detalles)
    assert all(s["autorizada"] is None for s in datos["solicitudes"])
    assert all(s["condicion"] == "Regular" for s in datos["solicitudes"])


def test_detalle_de_pedido_inexistente_devuelve_404(client, api_auth):
    resp = client.get("/api/authorizations/9999",
                      headers=api_auth(ROL_ALIMENTACION))
    assert_error(resp, 404)


# --- Autorización (15.2 y 15.4) --------------------------------------------

def test_autorizar_parcialmente_calcula_los_totales(flask_app, client, api_auth):
    pedido_id, detalles = crear_pedido(flask_app)
    resp = client.put(
        f"/api/authorizations/{pedido_id}",
        json=cuerpo(detalles, autorizadas={detalles[0], detalles[2]}),
        headers=api_auth(ROL_ALIMENTACION),
    )
    assert resp.status_code == 200
    datos = resp.get_json()
    assert datos["estado"] == "Autorizado"
    assert datos["totales"]["pedidas"] == 3
    assert datos["totales"]["autorizadas"] == 2
    por_id = {s["detalle_id"]: s["autorizada"] for s in datos["solicitudes"]}
    assert por_id == {detalles[0]: True, detalles[1]: False, detalles[2]: True}
    assert datos["resolucion"]["motivo_rechazo"] is None


def test_autorizar_todas_las_solicitudes(flask_app, client, api_auth):
    pedido_id, detalles = crear_pedido(flask_app)
    resp = client.put(
        f"/api/authorizations/{pedido_id}",
        json=cuerpo(detalles, autorizadas=set(detalles)),
        headers=api_auth(ROL_ALIMENTACION),
    )
    assert resp.get_json()["totales"]["autorizadas"] == 3


def test_autorizar_no_modifica_la_solicitud_original(flask_app, client, api_auth):
    pedido_id, detalles = crear_pedido(flask_app)
    antes = snapshot_pedido(flask_app, pedido_id)
    client.put(
        f"/api/authorizations/{pedido_id}",
        json=cuerpo(detalles, autorizadas={detalles[0]}),
        headers=api_auth(ROL_ALIMENTACION),
    )
    assert snapshot_pedido(flask_app, pedido_id) == antes


def _auditoria(app, pedido_id, accion):
    """Devuelve el único registro de auditoría de esa acción sobre el pedido."""
    with app.app_context():
        fila = models.OperationHistory.query.filter_by(
            entidad="pedido", entidad_id=pedido_id, accion=accion
        ).one()
        return fila.usuario_id, fila.detalle


def test_autorizar_registra_auditoria_con_detalle(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    pedido_id, detalles = crear_pedido(flask_app)
    client.put(
        f"/api/authorizations/{pedido_id}",
        json=cuerpo(detalles, autorizadas={detalles[0]}),
        headers=headers,
    )
    with flask_app.app_context():
        actor_id = models.User.find_by_email("api-servicio-de-alimentacion@test.com").id
    usuario_id, detalle = _auditoria(flask_app, pedido_id, "autorizar")
    assert usuario_id == actor_id
    assert detalle == {"autorizadas": 1, "no_autorizadas": 2}


def test_rechazar_registra_auditoria_con_motivo(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    pedido_id, _ = crear_pedido(flask_app)
    client.post(
        f"/api/authorizations/{pedido_id}/reject",
        json={"motivo": "Sin personal"},
        headers=headers,
    )
    _, detalle = _auditoria(flask_app, pedido_id, "rechazar")
    assert detalle == {"motivo": "Sin personal"}


def test_autorizar_un_pedido_ya_resuelto_devuelve_409(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    pedido_id, detalles = crear_pedido(flask_app)
    url = f"/api/authorizations/{pedido_id}"
    assert client.put(url, json=cuerpo(detalles, set(detalles)),
                      headers=headers).status_code == 200
    assert_error(client.put(url, json=cuerpo(detalles), headers=headers), 409)


def test_autorizar_un_pedido_rechazado_devuelve_409(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    pedido_id, detalles = crear_pedido(flask_app)
    client.post(f"/api/authorizations/{pedido_id}/reject", headers=headers)
    resp = client.put(
        f"/api/authorizations/{pedido_id}", json=cuerpo(detalles), headers=headers)
    assert_error(resp, 409)


def test_autorizar_pedido_inexistente_devuelve_404(client, api_auth):
    resp = client.put(
        "/api/authorizations/9999", json=cuerpo([1]), headers=api_auth(ROL_ALIMENTACION)
    )
    assert_error(resp, 404)


def test_autorizar_solicitud_ajena_devuelve_400_y_no_guarda_nada(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    pedido_id, detalles = crear_pedido(flask_app, fecha=HOY)
    _, ajenos = crear_pedido(flask_app, fecha=HOY -
                             timedelta(days=1), sector="Quirofano")
    resp = client.put(
        f"/api/authorizations/{pedido_id}",
        json=cuerpo(detalles + ajenos[:1], set(detalles)),
        headers=headers,
    )
    assert_error(resp, 400)
    detalle = client.get(
        f"/api/authorizations/{pedido_id}", headers=headers).get_json()
    assert detalle["estado"] == "Confirmado"
    assert detalle["resolucion"] is None


def test_autorizar_con_solicitudes_faltantes_devuelve_400(flask_app, client, api_auth):
    pedido_id, detalles = crear_pedido(flask_app)
    resp = client.put(
        f"/api/authorizations/{pedido_id}",
        json=cuerpo(detalles[:2]),
        headers=api_auth(ROL_ALIMENTACION),
    )
    assert_error(resp, 400)


@pytest.mark.parametrize("body", [
    {}, {"solicitudes": []}, {"solicitudes": "x"},
    {"solicitudes": [{"detalle_id": "1", "autorizada": True}]},
    {"solicitudes": [{"detalle_id": 1, "autorizada": "si"}]},
    {"solicitudes": [{"detalle_id": 1, "autorizada": True},
                     {"detalle_id": 1, "autorizada": False}]},
])
def test_autorizar_con_cuerpo_invalido_devuelve_400(flask_app, client, api_auth, body):
    pedido_id, _ = crear_pedido(flask_app)
    resp = client.put(
        f"/api/authorizations/{pedido_id}", json=body, headers=api_auth(ROL_ALIMENTACION)
    )
    assert_error(resp, 400)


# --- Rechazo (15.3) --------------------------------------------------------

def test_rechazar_con_motivo(flask_app, client, api_auth):
    pedido_id, _ = crear_pedido(flask_app)
    resp = client.post(
        f"/api/authorizations/{pedido_id}/reject",
        json={"motivo": "  Sin personal habilitado  "},
        headers=api_auth(ROL_ALIMENTACION),
    )
    assert resp.status_code == 200
    datos = resp.get_json()
    assert datos["estado"] == "Rechazado"
    assert datos["resolucion"]["motivo_rechazo"] == "Sin personal habilitado"
    assert datos["totales"]["autorizadas"] == 0
    assert all(s["autorizada"] is False for s in datos["solicitudes"])


def test_rechazar_sin_motivo_ni_cuerpo(flask_app, client, api_auth):
    pedido_id, _ = crear_pedido(flask_app)
    resp = client.post(
        f"/api/authorizations/{pedido_id}/reject", headers=api_auth(ROL_ALIMENTACION)
    )
    assert resp.status_code == 200
    assert resp.get_json()["resolucion"]["motivo_rechazo"] is None


def test_rechazar_no_modifica_la_solicitud_original_y_audita(flask_app, client, api_auth):
    pedido_id, _ = crear_pedido(flask_app)
    antes = snapshot_pedido(flask_app, pedido_id)
    auditoria = contar_auditoria(flask_app)
    client.post(
        f"/api/authorizations/{pedido_id}/reject", headers=api_auth(ROL_ALIMENTACION))
    assert snapshot_pedido(flask_app, pedido_id) == antes
    assert contar_auditoria(flask_app) == auditoria + 1


def test_rechazar_un_pedido_ya_resuelto_devuelve_409(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    pedido_id, detalles = crear_pedido(flask_app)
    client.put(f"/api/authorizations/{pedido_id}",
               json=cuerpo(detalles, set(detalles)), headers=headers)
    assert_error(client.post(
        f"/api/authorizations/{pedido_id}/reject", headers=headers), 409)


def test_rechazar_dos_veces_devuelve_409(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    pedido_id, _ = crear_pedido(flask_app)
    url = f"/api/authorizations/{pedido_id}/reject"
    assert client.post(url, headers=headers).status_code == 200
    assert_error(client.post(url, headers=headers), 409)


def test_rechazar_pedido_inexistente_devuelve_404(client, api_auth):
    resp = client.post("/api/authorizations/9999/reject",
                       headers=api_auth(ROL_ALIMENTACION))
    assert_error(resp, 404)


def test_rechazar_con_motivo_demasiado_largo_devuelve_400(flask_app, client, api_auth):
    pedido_id, _ = crear_pedido(flask_app)
    resp = client.post(
        f"/api/authorizations/{pedido_id}/reject",
        json={"motivo": "x" * 256},
        headers=api_auth(ROL_ALIMENTACION),
    )
    assert_error(resp, 400)


def test_rechazar_registra_auditoria_con_motivo(flask_app, client, api_auth):
    headers = api_auth(ROL_ALIMENTACION)
    pedido_id, _ = crear_pedido(flask_app)
    client.post(
        f"/api/authorizations/{pedido_id}/reject",
        json={"motivo": "Sin personal"},
        headers=headers,
    )
    _, detalle = _auditoria(flask_app, pedido_id, "rechazar")
    assert detalle == {"motivo": "Sin personal"}
