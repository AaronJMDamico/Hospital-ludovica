"""Cupos: servicio de consulta y endpoints de la API."""
from datetime import timedelta

import pytest

from app.database.models import Configuration, OperationHistory, Quota, RequestDetail
from app.extensions import db
from app.services.api.quotas import (
    cantidad_de_cupo,
    cupos_de_sector,
    fecha_actual,
    obtener_cupo,
)
from tests.api.api_helpers import (  # noqa: F401
    api_auth,
    assert_error,
    crear_sector,
    modificar_usuario,
)
from tests.api.cupos_helpers import (
    cambiar_cantidad_cupo,
    comida_id,
    crear_cupo,
    registrar_entregas,
)

ID_INEXISTENTE = 999999
ALIMENTACION = "Servicio de Alimentacion"
JEFE = "Jefe de Servicio"
COMEDOR = "Sector Comedor"

CAMPOS_INVALIDOS = [
    ("sector_id", {"sector_id": "5"}),
    ("sector_id", {"sector_id": True}),
    ("sector_id", {"sector_id": None}),
    ("cantidad", {"cantidad": "10"}),
    ("cantidad", {"cantidad": 10.5}),
    ("cantidad", {"cantidad": True}),
    ("cantidad", {"cantidad": None}),
    ("comida", {"comida": "Brunch"}),
    ("comida", {"comida": 3}),
    ("comida", {"comida": ""}),
]


# --- Ayudas ----------------------------------------------------------------

def _cuerpo(sector_id, comida="Almuerzo", cantidad=10):
    """Arma el JSON de alta o modificación de un cupo."""
    return {"sector_id": sector_id, "comida": comida, "cantidad": cantidad}


def _listar(client, headers, **parametros):
    """Hace GET /api/quotas con los parámetros de query indicados."""
    return client.get("/api/quotas", headers=headers, query_string=parametros)


def _claves(resp):
    """Devuelve la lista de (sector, comida) del listado, en el orden recibido."""
    return [(i["sector"]["nombre"], i["comida"]) for i in resp.get_json()["items"]]


def _contar_cupos(app):
    """Cantidad de cupos guardados."""
    with app.app_context():
        return db.session.scalar(db.select(db.func.count(Quota.id)))


def _datos_cupo(app, cupo_id):
    """Devuelve (sector_id, tipo_comida_id, cantidad) del cupo guardado."""
    with app.app_context():
        cupo = db.session.get(Quota, cupo_id)
        return cupo.sector_id, cupo.tipo_comida_id, cupo.cantidad


def _auditorias_de_cupos(app):
    """Ids de usuario de todos los registros de auditoría de cupos."""
    with app.app_context():
        filas = db.session.scalars(
            db.select(OperationHistory).where(OperationHistory.entidad == "cupo")
        ).all()
        return [fila.usuario_id for fila in filas]


def _condiciones_de_solicitudes(app):
    """Condiciones (Regular o Excepción) de todas las solicitudes, ordenadas."""
    with app.app_context():
        detalles = db.session.scalars(db.select(RequestDetail)).all()
        return sorted(detalle.condicion.nombre for detalle in detalles)


def _items_por_pagina(app, cantidad):
    """Cambia la cantidad de elementos por página de los ajustes."""
    with app.app_context():
        Configuration.obtener().items_por_pagina = cantidad
        db.session.commit()


def _id_de(client, headers):
    """Id del usuario autenticado."""
    return client.get("/api/auth/me", headers=headers).get_json()["id"]


def _modificar(client, headers, cupo_id, sector, comida, cantidad):
    """Hace PUT /api/quotas/<id> con los tres valores indicados."""
    return client.put(
        f"/api/quotas/{cupo_id}", json=_cuerpo(sector, comida, cantidad), headers=headers
    )


# --- Servicio ----------------------------------------------------------------

def test_consulta_de_cupos_por_sector_y_comida(flask_app):
    """Verifica que el servicio devuelve el cupo exacto, None si no existe, y no distingue sectores inactivos."""
    sector = crear_sector(flask_app, "Sector A")
    otro = crear_sector(flask_app, "Sector B")
    inactivo = crear_sector(flask_app, "Sector inactivo", activo=False)
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    crear_cupo(flask_app, inactivo, "Cena", 4)
    almuerzo = comida_id(flask_app, "Almuerzo")
    cena = comida_id(flask_app, "Cena")
    with flask_app.app_context():
        cupo = obtener_cupo(sector, almuerzo)
        assert (cupo.id, cupo.cantidad) == (cupo_id, 5)
        assert obtener_cupo(otro, almuerzo) is None
        assert obtener_cupo(sector, cena) is None
        assert obtener_cupo(ID_INEXISTENTE, ID_INEXISTENTE) is None
        assert obtener_cupo(inactivo, cena).cantidad == 4


def test_cantidad_y_cupos_de_un_sector(flask_app):
    """Verifica la cantidad (0 sin cupo), que refleje cambios, y el dict de cupos por comida."""
    sector = crear_sector(flask_app, "Sector A")
    otro = crear_sector(flask_app, "Sector B")
    desayuno_cupo = crear_cupo(flask_app, sector, "Desayuno", 3)
    crear_cupo(flask_app, sector, "Cena", 7)
    crear_cupo(flask_app, otro, "Almuerzo", 20)
    desayuno = comida_id(flask_app, "Desayuno")
    cena = comida_id(flask_app, "Cena")
    merienda = comida_id(flask_app, "Merienda")
    with flask_app.app_context():
        assert cantidad_de_cupo(sector, desayuno) == 3
        assert cantidad_de_cupo(sector, merienda) == 0
        assert cupos_de_sector(sector) == {desayuno: 3, cena: 7}
        assert cupos_de_sector(ID_INEXISTENTE) == {}
    cambiar_cantidad_cupo(flask_app, desayuno_cupo, 9)
    with flask_app.app_context():
        assert cantidad_de_cupo(sector, desayuno) == 9


# --- Acceso y permisos ------------------------------------------------------

@pytest.mark.parametrize(
    "metodo,ruta",
    [
        ("get", "/api/quotas"),
        ("post", "/api/quotas"),
        ("get", "/api/quotas/1"),
        ("put", "/api/quotas/1"),
    ],
)
def test_los_cupos_exigen_token(client, metodo, ruta):
    """Verifica que sin token o con un token inventado se responde 401, también antes que un 404."""
    for headers in ({}, {"Authorization": "Bearer token-inventado"}):
        resp = getattr(client, metodo)(ruta, json=_cuerpo(1), headers=headers)
        assert_error(resp, 401)


@pytest.mark.parametrize("rol,gestiona", [(ALIMENTACION, True), (JEFE, False), (COMEDOR, False)])
def test_permisos_de_cupos_segun_el_rol(flask_app, client, api_auth, rol, gestiona):
    """Verifica que los tres roles leen cupos y que solo Servicio de Alimentación los crea y modifica."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    headers = api_auth(rol, sector_id=sector if rol == JEFE else None)
    assert _listar(client, headers).status_code == 200
    assert client.get(f"/api/quotas/{cupo_id}", headers=headers).status_code == 200

    alta = client.post("/api/quotas", json=_cuerpo(sector, "Cena"), headers=headers)
    cambio = _modificar(client, headers, cupo_id, sector, "Almuerzo", 99)
    if gestiona:
        assert alta.status_code == 201
        assert cambio.status_code == 200
        return
    assert_error(alta, 403)
    assert_error(cambio, 403)
    assert _contar_cupos(flask_app) == 1
    assert _datos_cupo(flask_app, cupo_id)[2] == 5
    assert _auditorias_de_cupos(flask_app) == []


def test_el_permiso_se_evalua_antes_que_las_reglas_del_endpoint(flask_app, client, api_auth):
    """Verifica que un rol sin permiso recibe 403 aunque el cupo no exista o el cuerpo sea inválido."""
    headers = api_auth(COMEDOR)
    assert_error(client.post("/api/quotas", json={"cantidad": "x"}, headers=headers), 403)
    assert_error(client.put(f"/api/quotas/{ID_INEXISTENTE}", json=[1], headers=headers), 403)
    assert_error(client.put(f"/api/quotas/{ID_INEXISTENTE}", json=_cuerpo(1), headers=headers), 403)


def test_el_administrador_no_accede_a_los_cupos_por_la_api(flask_app, client, api_auth):
    """Verifica que un usuario con rol Administrador recibe 403 en todos los endpoints de cupos."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    email = "admin-api@test.com"
    headers = api_auth(COMEDOR, email=email)
    modificar_usuario(flask_app, email, rol="Administrador")
    for metodo, ruta in (
        ("get", "/api/quotas"),
        ("post", "/api/quotas"),
        ("get", f"/api/quotas/{cupo_id}"),
        ("put", f"/api/quotas/{cupo_id}"),
    ):
        resp = getattr(client, metodo)(ruta, json=_cuerpo(sector), headers=headers)
        assert_error(resp, 403)


def test_no_existe_el_borrado_de_cupos(flask_app, client, api_auth):
    """Verifica que DELETE /api/quotas/<id> responde 405 y no borra nada."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    resp = client.delete(f"/api/quotas/{cupo_id}", headers=api_auth(ALIMENTACION))
    assert_error(resp, 405)
    assert _contar_cupos(flask_app) == 1


def test_alcance_por_sector_del_jefe_de_servicio(flask_app, client, api_auth):
    """Verifica que el Jefe solo ve los cupos de su sector, en el listado y en el detalle."""
    propio = crear_sector(flask_app, "Sector propio")
    ajeno = crear_sector(flask_app, "Sector ajeno")
    cupo_propio = crear_cupo(flask_app, propio, "Almuerzo", 1)
    cupo_ajeno = crear_cupo(flask_app, ajeno, "Almuerzo", 2)
    jefe = api_auth(JEFE, sector_id=propio)

    assert _claves(_listar(client, jefe)) == [("Sector propio", "Almuerzo")]
    assert _claves(_listar(client, jefe, sector=propio)) == [("Sector propio", "Almuerzo")]
    assert_error(_listar(client, jefe, sector=ajeno), 403)
    assert_error(_listar(client, jefe, sector="abc"), 400)

    assert client.get(f"/api/quotas/{cupo_propio}", headers=jefe).status_code == 200
    assert_error(client.get(f"/api/quotas/{cupo_ajeno}", headers=jefe), 403)
    assert_error(client.get(f"/api/quotas/{ID_INEXISTENTE}", headers=jefe), 404)

    for rol in (ALIMENTACION, COMEDOR):
        assert len(_claves(_listar(client, api_auth(rol)))) == 2


def test_jefe_sin_sector_no_accede_a_los_cupos(flask_app, client, api_auth):
    """Verifica que un Jefe de Servicio sin sector recibe 403 y no acceso a todos los cupos."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    headers = api_auth(JEFE, sector_id=None)
    assert_error(_listar(client, headers), 403)
    assert_error(client.get(f"/api/quotas/{cupo_id}", headers=headers), 403)


# --- Alta, consulta y modificación ------------------------------------------

def test_crear_y_consultar_un_cupo(flask_app, client, api_auth):
    """Verifica el alta (201, formato, normalización de la comida, auditoría) y la consulta por id."""
    sector = crear_sector(flask_app, "Quirofano de prueba")
    headers = api_auth(ALIMENTACION)
    resp = client.post("/api/quotas", json=_cuerpo(sector, "  aLmUeRzO ", 10), headers=headers)
    assert resp.status_code == 201, resp.get_data(as_text=True)
    cupo = resp.get_json()
    assert set(cupo) == {"id", "sector", "comida", "cantidad", "fecha_creacion", "fecha_modificacion"}
    assert cupo["sector"] == {"id": sector, "nombre": "Quirofano de prueba"}
    assert (cupo["comida"], cupo["cantidad"]) == ("Almuerzo", 10)
    assert cupo["fecha_creacion"].endswith("Z")
    assert cupo["fecha_modificacion"] is None
    assert _datos_cupo(flask_app, cupo["id"]) == (sector, comida_id(flask_app, "Almuerzo"), 10)
    assert _auditorias_de_cupos(flask_app) == [_id_de(client, headers)]

    detalle = client.get(f"/api/quotas/{cupo['id']}", headers=headers)
    assert detalle.status_code == 200
    assert detalle.get_json() == cupo
    assert_error(client.get(f"/api/quotas/{ID_INEXISTENTE}", headers=headers), 404)


def test_modificar_un_cupo(flask_app, client, api_auth):
    """Verifica que PUT reemplaza sector, comida y cantidad, completa la fecha de modificación y audita."""
    origen = crear_sector(flask_app, "Sector origen")
    destino = crear_sector(flask_app, "Sector destino")
    cupo_id = crear_cupo(flask_app, origen, "Almuerzo", 5)
    headers = api_auth(ALIMENTACION)

    mismo = _modificar(client, headers, cupo_id, origen, "Almuerzo", 12)
    assert mismo.status_code == 200, mismo.get_data(as_text=True)
    assert mismo.get_json()["cantidad"] == 12
    assert mismo.get_json()["fecha_modificacion"].endswith("Z")

    movido = _modificar(client, headers, cupo_id, destino, "Cena", 8)
    assert movido.status_code == 200
    assert movido.get_json()["sector"]["id"] == destino
    assert movido.get_json()["comida"] == "Cena"
    assert _datos_cupo(flask_app, cupo_id) == (destino, comida_id(flask_app, "Cena"), 8)

    assert _auditorias_de_cupos(flask_app) == [_id_de(client, headers)] * 2
    assert_error(_modificar(client, headers, ID_INEXISTENTE, destino, "Cena", 8), 404)


@pytest.mark.parametrize("metodo", ["post", "put"])
def test_datos_invalidos_responden_400_y_no_cambian_nada(flask_app, client, api_auth, metodo):
    """Verifica que tipos inválidos, campos faltantes y cuerpos que no son objeto dan 400 en POST y PUT."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    antes = _datos_cupo(flask_app, cupo_id)
    ruta = "/api/quotas" if metodo == "post" else f"/api/quotas/{cupo_id}"
    headers = api_auth(ALIMENTACION)
    enviar = getattr(client, metodo)

    for campo, cambio in CAMPOS_INVALIDOS:
        resp = enviar(ruta, json={**_cuerpo(sector, "Cena", 7), **cambio}, headers=headers)
        assert campo in assert_error(resp, 400)["error"]["detalles"]
    for faltante in ("sector_id", "comida", "cantidad"):
        cuerpo = _cuerpo(sector, "Cena", 7)
        del cuerpo[faltante]
        resp = enviar(ruta, json=cuerpo, headers=headers)
        assert faltante in assert_error(resp, 400)["error"]["detalles"]
    for cuerpo in ([1, 2], "texto"):
        assert_error(enviar(ruta, json=cuerpo, headers=headers), 400)

    assert _contar_cupos(flask_app) == 1
    assert _datos_cupo(flask_app, cupo_id) == antes
    assert _auditorias_de_cupos(flask_app) == []


# --- Listado ------------------------------------------------------------------

def test_listado_de_cupos_orden_filtros_y_paginacion(flask_app, client, api_auth):
    """Verifica el orden por sector y comida, los filtros (válidos e inválidos) y la paginación."""
    zeta = crear_sector(flask_app, "Z Sector")
    alfa = crear_sector(flask_app, "A Sector")
    crear_cupo(flask_app, zeta, "Almuerzo", 1)
    crear_cupo(flask_app, alfa, "Cena", 2)
    crear_cupo(flask_app, alfa, "Desayuno", 3)
    headers = api_auth(ALIMENTACION)

    todos = _listar(client, headers)
    assert todos.status_code == 200
    assert _claves(todos) == [("A Sector", "Desayuno"), ("A Sector", "Cena"), ("Z Sector", "Almuerzo")]

    assert _claves(_listar(client, headers, sector=alfa)) == [("A Sector", "Desayuno"), ("A Sector", "Cena")]
    assert _claves(_listar(client, headers, comida="Almuerzo")) == [("Z Sector", "Almuerzo")]
    assert _claves(_listar(client, headers, sector=alfa, comida="Cena")) == [("A Sector", "Cena")]
    assert _claves(_listar(client, headers, sector=zeta, comida="Cena")) == []
    assert_error(_listar(client, headers, sector="abc"), 400)
    assert_error(_listar(client, headers, comida="Brunch"), 400)

    _items_por_pagina(flask_app, 2)
    primera = _listar(client, headers, page=1).get_json()
    assert len(primera["items"]) == 2
    assert (primera["total"], primera["pagina"], primera["paginas"], primera["por_pagina"]) == (3, 1, 2, 2)
    segunda = _listar(client, headers, page=2).get_json()
    assert len(segunda["items"]) == 1
    assert segunda["pagina"] == 2


# --- Reglas de negocio --------------------------------------------------------

@pytest.mark.parametrize("metodo", ["post", "put"])
def test_reglas_de_cantidad_y_sector(flask_app, client, api_auth, metodo):
    """Verifica que la cantidad debe ser mayor que cero y el sector existente y activo, en POST y PUT."""
    sector = crear_sector(flask_app, "Sector A")
    inactivo = crear_sector(flask_app, "Sector inactivo", activo=False)
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    antes = _datos_cupo(flask_app, cupo_id)
    ruta = "/api/quotas" if metodo == "post" else f"/api/quotas/{cupo_id}"
    headers = api_auth(ALIMENTACION)
    enviar = getattr(client, metodo)

    for cantidad in (0, -1, -50):
        resp = enviar(ruta, json=_cuerpo(sector, "Cena", cantidad), headers=headers)
        assert "cantidad" in assert_error(resp, 400)["error"]["detalles"]
    resp = enviar(ruta, json=_cuerpo(inactivo, "Cena", 5), headers=headers)
    assert "sector_id" in assert_error(resp, 400)["error"]["detalles"]
    assert_error(enviar(ruta, json=_cuerpo(ID_INEXISTENTE, "Cena", 5), headers=headers), 400)

    assert _contar_cupos(flask_app) == 1
    assert _datos_cupo(flask_app, cupo_id) == antes
    assert _auditorias_de_cupos(flask_app) == []


def test_un_solo_cupo_por_sector_y_comida(flask_app, client, api_auth):
    """Verifica el 409 por combinación repetida en POST y PUT, y que solo la combinación exacta entra en conflicto."""
    uno = crear_sector(flask_app, "Sector 1")
    dos = crear_sector(flask_app, "Sector 2")
    almuerzo = crear_cupo(flask_app, uno, "Almuerzo", 5)
    cena = crear_cupo(flask_app, uno, "Cena", 7)
    headers = api_auth(ALIMENTACION)

    assert_error(client.post("/api/quotas", json=_cuerpo(uno, "almuerzo", 20), headers=headers), 409)
    assert_error(_modificar(client, headers, cena, uno, "Almuerzo", 9), 409)
    assert _datos_cupo(flask_app, almuerzo)[2] == 5
    assert _datos_cupo(flask_app, cena)[2] == 7
    assert _contar_cupos(flask_app) == 2
    assert _auditorias_de_cupos(flask_app) == []

    assert client.post("/api/quotas", json=_cuerpo(uno, "Desayuno"), headers=headers).status_code == 201
    assert client.post("/api/quotas", json=_cuerpo(dos, "Almuerzo"), headers=headers).status_code == 201
    assert _modificar(client, headers, almuerzo, uno, "Almuerzo", 6).status_code == 200
    assert _contar_cupos(flask_app) == 4


def test_modificar_un_cupo_no_altera_las_solicitudes_ya_registradas(flask_app, client, api_auth):
    """Verifica que cambiar un cupo no modifica la condición Regular o Excepción de pedidos existentes."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 2)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=2, excepciones=1)
    antes = _condiciones_de_solicitudes(flask_app)
    assert antes == ["Excepcion", "Regular", "Regular"]
    resp = _modificar(client, api_auth(ALIMENTACION), cupo_id, sector, "Almuerzo", 50)
    assert resp.status_code == 200
    assert _condiciones_de_solicitudes(flask_app) == antes


def test_la_cantidad_no_puede_quedar_por_debajo_de_lo_entregado(flask_app, client, api_auth):
    """Verifica que solo cuentan las comidas regulares entregadas hoy en el sector y la comida del cupo."""
    sector = crear_sector(flask_app, "Sector A")
    otro = crear_sector(flask_app, "Sector B")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 10)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=3, excepciones=5)
    registrar_entregas(flask_app, otro, "Almuerzo", regulares=9)
    registrar_entregas(flask_app, sector, "Cena", regulares=9)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=9, fecha=fecha_actual() - timedelta(days=1))
    headers = api_auth(ALIMENTACION)

    rechazado = _modificar(client, headers, cupo_id, sector, "Almuerzo", 2)
    assert "3" in assert_error(rechazado, 400)["error"]["detalles"]["cantidad"]
    assert _datos_cupo(flask_app, cupo_id)[2] == 10
    assert _auditorias_de_cupos(flask_app) == []

    assert _modificar(client, headers, cupo_id, sector, "Almuerzo", 3).status_code == 200
    assert _modificar(client, headers, cupo_id, sector, "Almuerzo", 4).status_code == 200


def test_lo_entregado_se_calcula_sobre_la_combinacion_resultante_y_no_aplica_al_alta(flask_app, client, api_auth):
    """Verifica que al cambiar la comida se valida contra la comida nueva y que crear un cupo no mira lo entregado."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 10)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=4)
    registrar_entregas(flask_app, sector, "Cena", regulares=3)
    headers = api_auth(ALIMENTACION)

    assert_error(_modificar(client, headers, cupo_id, sector, "Cena", 2), 400)
    assert _modificar(client, headers, cupo_id, sector, "Cena", 3).status_code == 200

    alta = client.post("/api/quotas", json=_cuerpo(sector, "Almuerzo", 1), headers=headers)
    assert alta.status_code == 201