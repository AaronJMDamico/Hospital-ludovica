"""Cupos: servicio de consulta y endpoints de la API."""
from datetime import timedelta

import pytest

from app.database.models import Configuration, OperationHistory, Quota, RequestDetail
from app.extensions import db
from app.services.quotas import (
    cantidad_de_cupo,
    cupos_de_sector,
    fecha_actual,
    obtener_cupo,
)
from tests.api_helpers import api_auth, assert_error, crear_sector  # noqa: F401
from tests.cupos_helpers import (
    cambiar_cantidad_cupo,
    comida_id,
    crear_cupo,
    registrar_entregas,
)

ID_INEXISTENTE = 999999
ALIMENTACION = "Servicio de Alimentacion"
JEFE = "Jefe de Servicio"
COMEDOR = "Sector Comedor"


def test_obtener_cupo_devuelve_el_cupo_del_sector_y_la_comida(flask_app):
    """Verifica que obtener_cupo devuelve el cupo de la combinación sector y comida pedida."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    almuerzo = comida_id(flask_app, "Almuerzo")
    with flask_app.app_context():
        cupo = obtener_cupo(sector, almuerzo)
        assert cupo is not None
        assert cupo.id == cupo_id
        assert cupo.cantidad == 5


def test_obtener_cupo_devuelve_none_si_no_hay_cupo(flask_app):
    """Verifica que obtener_cupo devuelve None cuando la combinación no tiene cupo."""
    sector = crear_sector(flask_app, "Sector A")
    almuerzo = comida_id(flask_app, "Almuerzo")
    with flask_app.app_context():
        assert obtener_cupo(sector, almuerzo) is None


def test_obtener_cupo_no_mezcla_sectores_ni_comidas(flask_app):
    """Verifica que un cupo de otro sector o de otra comida no se devuelve."""
    sector_a = crear_sector(flask_app, "Sector A")
    sector_b = crear_sector(flask_app, "Sector B")
    crear_cupo(flask_app, sector_a, "Almuerzo", 5)
    almuerzo = comida_id(flask_app, "Almuerzo")
    cena = comida_id(flask_app, "Cena")
    with flask_app.app_context():
        assert obtener_cupo(sector_b, almuerzo) is None
        assert obtener_cupo(sector_a, cena) is None


def test_obtener_cupo_con_ids_inexistentes_devuelve_none(flask_app):
    """Verifica que ids que no existen no lanzan error y devuelven None."""
    with flask_app.app_context():
        assert obtener_cupo(ID_INEXISTENTE, ID_INEXISTENTE) is None


def test_obtener_cupo_incluye_sectores_inactivos(flask_app):
    """Verifica que el cupo de un sector inactivo se sigue consultando (trazabilidad histórica)."""
    sector = crear_sector(flask_app, "Sector inactivo", activo=False)
    crear_cupo(flask_app, sector, "Cena", 4)
    cena = comida_id(flask_app, "Cena")
    with flask_app.app_context():
        cupo = obtener_cupo(sector, cena)
        assert cupo is not None
        assert cupo.cantidad == 4


def test_cantidad_de_cupo_devuelve_la_cantidad_definida(flask_app):
    """Verifica que cantidad_de_cupo devuelve la cantidad del cupo existente."""
    sector = crear_sector(flask_app, "Sector A")
    crear_cupo(flask_app, sector, "Desayuno", 8)
    desayuno = comida_id(flask_app, "Desayuno")
    with flask_app.app_context():
        assert cantidad_de_cupo(sector, desayuno) == 8


def test_cantidad_de_cupo_es_cero_si_no_hay_cupo(flask_app):
    """Verifica que sin cupo definido la cantidad es 0 y no None."""
    sector = crear_sector(flask_app, "Sector A")
    merienda = comida_id(flask_app, "Merienda")
    with flask_app.app_context():
        resultado = cantidad_de_cupo(sector, merienda)
        assert resultado == 0
        assert resultado is not None


def test_cantidad_de_cupo_refleja_una_modificacion(flask_app):
    """Verifica que cantidad_de_cupo devuelve el valor actualizado tras modificar el cupo."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    almuerzo = comida_id(flask_app, "Almuerzo")
    with flask_app.app_context():
        assert cantidad_de_cupo(sector, almuerzo) == 5
    cambiar_cantidad_cupo(flask_app, cupo_id, 9)
    with flask_app.app_context():
        assert cantidad_de_cupo(sector, almuerzo) == 9


def test_cupos_de_sector_devuelve_una_cantidad_por_comida(flask_app):
    """Verifica que cupos_de_sector devuelve {tipo_comida_id: cantidad} solo con las comidas que tienen cupo."""
    sector = crear_sector(flask_app, "Sector A")
    otro = crear_sector(flask_app, "Sector B")
    crear_cupo(flask_app, sector, "Desayuno", 3)
    crear_cupo(flask_app, sector, "Cena", 7)
    crear_cupo(flask_app, otro, "Almuerzo", 20)
    desayuno = comida_id(flask_app, "Desayuno")
    cena = comida_id(flask_app, "Cena")
    with flask_app.app_context():
        assert cupos_de_sector(sector) == {desayuno: 3, cena: 7}


def test_cupos_de_sector_sin_cupos_devuelve_un_dict_vacio(flask_app):
    """Verifica que un sector sin cupos o inexistente devuelve un dict vacío."""
    sector = crear_sector(flask_app, "Sector A")
    with flask_app.app_context():
        assert cupos_de_sector(sector) == {}
        assert cupos_de_sector(ID_INEXISTENTE) == {}


# --- API: ayudas ----------------------------------------------------------

def _cuerpo(sector_id, comida="Almuerzo", cantidad=10):
    """Arma el JSON de alta o modificación de un cupo."""
    return {"sector_id": sector_id, "comida": comida, "cantidad": cantidad}


def _listar(client, headers, **parametros):
    """Hace GET /api/quotas con los parámetros de query indicados."""
    return client.get("/api/quotas", headers=headers, query_string=parametros)


def _claves(resp):
    """Devuelve la lista de (sector, comida) del listado, en el orden recibido."""
    return [
        (item["sector"]["nombre"], item["comida"])
        for item in resp.get_json()["items"]
    ]


def _contar_cupos(app):
    """Cantidad de cupos guardados."""
    with app.app_context():
        return db.session.scalar(db.select(db.func.count(Quota.id)))


def _datos_cupo(app, cupo_id):
    """Devuelve (sector_id, tipo_comida_id, cantidad) del cupo guardado."""
    with app.app_context():
        cupo = db.session.get(Quota, cupo_id)
        return cupo.sector_id, cupo.tipo_comida_id, cupo.cantidad


def _usuarios_auditados(app, cupo_id):
    """Ids de usuario de los registros de auditoría del cupo."""
    with app.app_context():
        filas = db.session.scalars(
            db.select(OperationHistory).where(
                OperationHistory.entidad == "cupo",
                OperationHistory.entidad_id == cupo_id,
            )
        ).all()
        return [fila.usuario_id for fila in filas]


def _items_por_pagina(app, cantidad):
    """Cambia la cantidad de elementos por página de los ajustes."""
    with app.app_context():
        Configuration.obtener().items_por_pagina = cantidad
        db.session.commit()


def _id_de(client, headers):
    """Id del usuario autenticado."""
    return client.get("/api/auth/me", headers=headers).get_json()["id"]


# --- API: acceso y permisos -----------------------------------------------

@pytest.mark.parametrize(
    "metodo,ruta",
    [
        ("get", "/api/quotas"),
        ("post", "/api/quotas"),
        ("get", "/api/quotas/1"),
        ("put", "/api/quotas/1"),
    ],
)
def test_cupos_exigen_token(client, metodo, ruta):
    """Verifica que todos los endpoints de cupos responden 401 sin token."""
    resp = getattr(client, metodo)(ruta, json=_cuerpo(1))
    assert_error(resp, 401)


@pytest.mark.parametrize(
    "rol,metodo,esperado",
    [
        (ALIMENTACION, "get", 200),
        (JEFE, "get", 200),
        (COMEDOR, "get", 200),
        (JEFE, "post", 403),
        (COMEDOR, "post", 403),
        (JEFE, "put", 403),
        (COMEDOR, "put", 403),
    ],
)
def test_permisos_de_cupos_segun_el_rol(flask_app, client, api_auth, rol, metodo, esperado):
    """Verifica que solo Alimentación gestiona cupos y que Jefe y Comedor solo los leen."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    headers = api_auth(rol, sector_id=sector if rol == JEFE else None)
    if metodo == "get":
        resp = client.get("/api/quotas", headers=headers)
    elif metodo == "post":
        resp = client.post("/api/quotas", json=_cuerpo(sector), headers=headers)
    else:
        resp = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, cantidad=99), headers=headers)
    if esperado == 200:
        assert resp.status_code == 200
    else:
        assert_error(resp, 403)
    assert _datos_cupo(flask_app, cupo_id)[2] == 5


def test_el_permiso_se_evalua_antes_que_la_existencia_del_cupo(flask_app, client, api_auth):
    """Verifica que un rol sin permiso recibe 403 aunque el cupo no exista."""
    sector = crear_sector(flask_app, "Sector A")
    headers = api_auth(COMEDOR)
    resp = client.put(f"/api/quotas/{ID_INEXISTENTE}", json=_cuerpo(sector), headers=headers)
    assert_error(resp, 403)


# --- API: POST /quotas ----------------------------------------------------

def test_crear_cupo_responde_201_con_el_formato_esperado(flask_app, client, api_auth):
    """Verifica que crear un cupo responde 201, devuelve el cupo serializado y lo guarda."""
    sector = crear_sector(flask_app, "Quirofano de prueba")
    headers = api_auth(ALIMENTACION)
    resp = client.post("/api/quotas", json=_cuerpo(sector, "Almuerzo", 10), headers=headers)
    assert resp.status_code == 201, resp.get_data(as_text=True)
    cuerpo = resp.get_json()
    assert isinstance(cuerpo["id"], int)
    assert cuerpo["sector"] == {"id": sector, "nombre": "Quirofano de prueba"}
    assert cuerpo["comida"] == "Almuerzo"
    assert cuerpo["cantidad"] == 10
    assert cuerpo["fecha_creacion"].endswith("Z")
    assert cuerpo["fecha_modificacion"] is None
    assert _datos_cupo(flask_app, cuerpo["id"]) == (sector, comida_id(flask_app, "Almuerzo"), 10)


def test_crear_cupo_acepta_la_comida_sin_importar_mayusculas_ni_espacios(flask_app, client, api_auth):
    """Verifica que la comida se normaliza al nombre canónico."""
    sector = crear_sector(flask_app, "Sector A")
    resp = client.post(
        "/api/quotas", json=_cuerpo(sector, "  cEnA "), headers=api_auth(ALIMENTACION)
    )
    assert resp.status_code == 201
    assert resp.get_json()["comida"] == "Cena"


def test_crear_cupo_registra_la_auditoria_con_el_usuario(flask_app, client, api_auth):
    """Verifica que al crear un cupo queda un registro de auditoría del usuario que lo hizo."""
    sector = crear_sector(flask_app, "Sector A")
    headers = api_auth(ALIMENTACION)
    cupo_id = client.post("/api/quotas", json=_cuerpo(sector), headers=headers).get_json()["id"]
    assert _usuarios_auditados(flask_app, cupo_id) == [_id_de(client, headers)]


@pytest.mark.parametrize(
    "campo,cambio",
    [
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
    ],
)
def test_crear_cupo_con_datos_invalidos_responde_400(flask_app, client, api_auth, campo, cambio):
    """Verifica que un campo con tipo o valor inválido responde 400 indicando el campo y no guarda nada."""
    sector = crear_sector(flask_app, "Sector A")
    cuerpo = {**_cuerpo(sector), **cambio}
    resp = client.post("/api/quotas", json=cuerpo, headers=api_auth(ALIMENTACION))
    respuesta = assert_error(resp, 400)
    assert campo in respuesta["error"]["detalles"]
    assert _contar_cupos(flask_app) == 0


@pytest.mark.parametrize("faltante", ["sector_id", "comida", "cantidad"])
def test_crear_cupo_sin_un_campo_obligatorio_responde_400(flask_app, client, api_auth, faltante):
    """Verifica que cada campo obligatorio ausente responde 400 indicando el campo."""
    sector = crear_sector(flask_app, "Sector A")
    cuerpo = _cuerpo(sector)
    del cuerpo[faltante]
    resp = client.post("/api/quotas", json=cuerpo, headers=api_auth(ALIMENTACION))
    respuesta = assert_error(resp, 400)
    assert faltante in respuesta["error"]["detalles"]


@pytest.mark.parametrize("cuerpo", [[1, 2], "texto", None])
def test_crear_cupo_con_un_cuerpo_que_no_es_un_objeto_responde_400(client, api_auth, cuerpo):
    """Verifica que un cuerpo que no es un objeto JSON responde 400."""
    resp = client.post("/api/quotas", json=cuerpo, headers=api_auth(ALIMENTACION))
    assert_error(resp, 400)


def test_crear_cupo_para_un_sector_inexistente_responde_400(flask_app, client, api_auth):
    """Verifica que un sector que no existe responde 400 y no guarda nada."""
    resp = client.post("/api/quotas", json=_cuerpo(ID_INEXISTENTE), headers=api_auth(ALIMENTACION))
    assert_error(resp, 400)
    assert _contar_cupos(flask_app) == 0


# --- API: GET /quotas -----------------------------------------------------

def test_listar_cupos_ordena_por_sector_y_luego_por_comida(flask_app, client, api_auth):
    """Verifica el orden: nombre de sector ascendente y, dentro del sector, tipo de comida."""
    zeta = crear_sector(flask_app, "Z Sector")
    alfa = crear_sector(flask_app, "A Sector")
    crear_cupo(flask_app, zeta, "Almuerzo", 1)
    crear_cupo(flask_app, alfa, "Cena", 2)
    crear_cupo(flask_app, alfa, "Desayuno", 3)
    resp = _listar(client, api_auth(ALIMENTACION))
    assert resp.status_code == 200
    assert _claves(resp) == [
        ("A Sector", "Desayuno"),
        ("A Sector", "Cena"),
        ("Z Sector", "Almuerzo"),
    ]


def test_listar_cupos_filtra_por_sector_y_por_comida(flask_app, client, api_auth):
    """Verifica que los filtros sector y comida funcionan solos y combinados."""
    uno = crear_sector(flask_app, "Sector 1")
    dos = crear_sector(flask_app, "Sector 2")
    crear_cupo(flask_app, uno, "Almuerzo", 1)
    crear_cupo(flask_app, uno, "Cena", 2)
    crear_cupo(flask_app, dos, "Almuerzo", 3)
    headers = api_auth(ALIMENTACION)
    assert _claves(_listar(client, headers, sector=uno)) == [("Sector 1", "Almuerzo"), ("Sector 1", "Cena")]
    assert _claves(_listar(client, headers, comida="Almuerzo")) == [("Sector 1", "Almuerzo"), ("Sector 2", "Almuerzo")]
    assert _claves(_listar(client, headers, sector=dos, comida="Almuerzo")) == [("Sector 2", "Almuerzo")]
    assert _claves(_listar(client, headers, sector=dos, comida="Cena")) == []


@pytest.mark.parametrize("parametros", [{"sector": "abc"}, {"comida": "Brunch"}])
def test_listar_cupos_con_filtros_invalidos_responde_400(client, api_auth, parametros):
    """Verifica que un filtro con formato inválido responde 400."""
    assert_error(_listar(client, api_auth(ALIMENTACION), **parametros), 400)


def test_listar_cupos_pagina_segun_los_ajustes(flask_app, client, api_auth):
    """Verifica que el listado respeta items_por_pagina y devuelve los datos de paginación."""
    sector = crear_sector(flask_app, "Sector A")
    for comida in ("Desayuno", "Almuerzo", "Merienda"):
        crear_cupo(flask_app, sector, comida, 1)
    _items_por_pagina(flask_app, 2)
    headers = api_auth(ALIMENTACION)
    primera = _listar(client, headers, page=1).get_json()
    assert len(primera["items"]) == 2
    assert (primera["total"], primera["pagina"], primera["paginas"], primera["por_pagina"]) == (3, 1, 2, 2)
    segunda = _listar(client, headers, page=2).get_json()
    assert len(segunda["items"]) == 1
    assert segunda["pagina"] == 2


def test_listar_cupos_el_jefe_solo_ve_los_de_su_sector(flask_app, client, api_auth):
    """Verifica que sin parámetro el Jefe de Servicio recibe únicamente los cupos de su sector."""
    propio = crear_sector(flask_app, "Sector propio")
    ajeno = crear_sector(flask_app, "Sector ajeno")
    crear_cupo(flask_app, propio, "Almuerzo", 1)
    crear_cupo(flask_app, ajeno, "Almuerzo", 2)
    headers = api_auth(JEFE, sector_id=propio)
    assert _claves(_listar(client, headers)) == [("Sector propio", "Almuerzo")]
    assert _claves(_listar(client, headers, sector=propio)) == [("Sector propio", "Almuerzo")]


def test_listar_cupos_el_jefe_no_puede_pedir_otro_sector(flask_app, client, api_auth):
    """Verifica que el Jefe de Servicio recibe 403 si pide el sector de otro."""
    propio = crear_sector(flask_app, "Sector propio")
    ajeno = crear_sector(flask_app, "Sector ajeno")
    headers = api_auth(JEFE, sector_id=propio)
    assert_error(_listar(client, headers, sector=ajeno), 403)


@pytest.mark.parametrize("rol", [ALIMENTACION, COMEDOR])
def test_listar_cupos_alimentacion_y_comedor_ven_todos_los_sectores(flask_app, client, api_auth, rol):
    """Verifica que Alimentación y Comedor no tienen restricción de sector."""
    uno = crear_sector(flask_app, "Sector 1")
    dos = crear_sector(flask_app, "Sector 2")
    crear_cupo(flask_app, uno, "Almuerzo", 1)
    crear_cupo(flask_app, dos, "Almuerzo", 2)
    assert len(_claves(_listar(client, api_auth(rol)))) == 2


# --- API: GET /quotas/<id> ------------------------------------------------

@pytest.mark.parametrize("rol", [ALIMENTACION, COMEDOR, JEFE])
def test_obtener_un_cupo_devuelve_sus_datos(flask_app, client, api_auth, rol):
    """Verifica que los tres roles pueden consultar un cupo (el Jefe, el de su sector)."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Merienda", 6)
    headers = api_auth(rol, sector_id=sector if rol == JEFE else None)
    resp = client.get(f"/api/quotas/{cupo_id}", headers=headers)
    assert resp.status_code == 200
    cuerpo = resp.get_json()
    assert cuerpo["id"] == cupo_id
    assert cuerpo["sector"] == {"id": sector, "nombre": "Sector A"}
    assert cuerpo["comida"] == "Merienda"
    assert cuerpo["cantidad"] == 6
    assert cuerpo["fecha_creacion"].endswith("Z")
    assert cuerpo["fecha_modificacion"] is None


def test_obtener_un_cupo_inexistente_responde_404(client, api_auth):
    """Verifica que un cupo que no existe responde 404."""
    assert_error(client.get(f"/api/quotas/{ID_INEXISTENTE}", headers=api_auth(ALIMENTACION)), 404)


def test_obtener_un_cupo_de_otro_sector_siendo_jefe_responde_403(flask_app, client, api_auth):
    """Verifica que el Jefe de Servicio no puede ver un cupo de otro sector."""
    propio = crear_sector(flask_app, "Sector propio")
    ajeno = crear_sector(flask_app, "Sector ajeno")
    cupo_ajeno = crear_cupo(flask_app, ajeno, "Almuerzo", 4)
    headers = api_auth(JEFE, sector_id=propio)
    assert_error(client.get(f"/api/quotas/{cupo_ajeno}", headers=headers), 403)


def test_obtener_un_cupo_inexistente_siendo_jefe_responde_404(flask_app, client, api_auth):
    """Verifica que para el Jefe de Servicio un cupo inexistente es 404 y no 403."""
    propio = crear_sector(flask_app, "Sector propio")
    headers = api_auth(JEFE, sector_id=propio)
    assert_error(client.get(f"/api/quotas/{ID_INEXISTENTE}", headers=headers), 404)


# --- API: PUT /quotas/<id> ------------------------------------------------

def test_modificar_un_cupo_responde_200_y_guarda_los_cambios(flask_app, client, api_auth):
    """Verifica que modificar un cupo devuelve el cupo actualizado, completa la fecha de modificación y persiste."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    resp = client.put(
        f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Almuerzo", 12), headers=api_auth(ALIMENTACION)
    )
    assert resp.status_code == 200, resp.get_data(as_text=True)
    cuerpo = resp.get_json()
    assert cuerpo["id"] == cupo_id
    assert cuerpo["cantidad"] == 12
    assert cuerpo["fecha_modificacion"].endswith("Z")
    assert _datos_cupo(flask_app, cupo_id)[2] == 12


def test_modificar_un_cupo_puede_cambiar_sector_y_comida(flask_app, client, api_auth):
    """Verifica que PUT reemplaza sector, comida y cantidad."""
    origen = crear_sector(flask_app, "Sector origen")
    destino = crear_sector(flask_app, "Sector destino")
    cupo_id = crear_cupo(flask_app, origen, "Almuerzo", 5)
    resp = client.put(
        f"/api/quotas/{cupo_id}", json=_cuerpo(destino, "Cena", 8), headers=api_auth(ALIMENTACION)
    )
    assert resp.status_code == 200
    cuerpo = resp.get_json()
    assert cuerpo["sector"]["id"] == destino
    assert cuerpo["comida"] == "Cena"
    assert _datos_cupo(flask_app, cupo_id) == (destino, comida_id(flask_app, "Cena"), 8)


def test_modificar_un_cupo_registra_la_auditoria_con_el_usuario(flask_app, client, api_auth):
    """Verifica que al modificar un cupo se suma un registro de auditoría del usuario que lo hizo."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    headers = api_auth(ALIMENTACION)
    client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Almuerzo", 7), headers=headers)
    assert _usuarios_auditados(flask_app, cupo_id) == [_id_de(client, headers)]


def test_modificar_un_cupo_inexistente_responde_404(flask_app, client, api_auth):
    """Verifica que modificar un cupo que no existe responde 404."""
    sector = crear_sector(flask_app, "Sector A")
    resp = client.put(
        f"/api/quotas/{ID_INEXISTENTE}", json=_cuerpo(sector), headers=api_auth(ALIMENTACION)
    )
    assert_error(resp, 404)


@pytest.mark.parametrize(
    "cambio",
    [
        {"sector_id": "5"},
        {"cantidad": "10"},
        {"cantidad": 2.5},
        {"comida": "Brunch"},
        {"sector_id": ID_INEXISTENTE},
    ],
)
def test_modificar_un_cupo_con_datos_invalidos_responde_400_y_no_cambia_nada(flask_app, client, api_auth, cambio):
    """Verifica que un cuerpo inválido en PUT responde 400 y deja el cupo como estaba."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    antes = _datos_cupo(flask_app, cupo_id)
    cuerpo = {**_cuerpo(sector, "Almuerzo", 9), **cambio}
    resp = client.put(f"/api/quotas/{cupo_id}", json=cuerpo, headers=api_auth(ALIMENTACION))
    assert_error(resp, 400)
    assert _datos_cupo(flask_app, cupo_id) == antes


# --- API: reglas de negocio -----------------------------------------------

def _auditorias_de_cupos(app):
    """Cantidad de registros de auditoría de cupos."""
    with app.app_context():
        return db.session.scalar(
            db.select(db.func.count(OperationHistory.id)).where(
                OperationHistory.entidad == "cupo"
            )
        )


def _condiciones_de_solicitudes(app):
    """Condiciones (Regular o Excepción) de todas las solicitudes, ordenadas."""
    with app.app_context():
        detalles = db.session.scalars(db.select(RequestDetail)).all()
        return sorted(detalle.condicion.nombre for detalle in detalles)


@pytest.mark.parametrize("cantidad", [0, -1, -50])
def test_crear_cupo_con_cantidad_no_positiva_responde_400(flask_app, client, api_auth, cantidad):
    """Verifica que una cantidad menor o igual a cero responde 400 en el campo cantidad y no guarda nada."""
    sector = crear_sector(flask_app, "Sector A")
    resp = client.post("/api/quotas", json=_cuerpo(sector, cantidad=cantidad), headers=api_auth(ALIMENTACION))
    cuerpo = assert_error(resp, 400)
    assert "cantidad" in cuerpo["error"]["detalles"]
    assert _contar_cupos(flask_app) == 0
    assert _auditorias_de_cupos(flask_app) == 0


@pytest.mark.parametrize("cantidad", [0, -1])
def test_modificar_un_cupo_con_cantidad_no_positiva_responde_400(flask_app, client, api_auth, cantidad):
    """Verifica que PUT rechaza una cantidad menor o igual a cero y deja el cupo como estaba."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    resp = client.put(
        f"/api/quotas/{cupo_id}", json=_cuerpo(sector, cantidad=cantidad), headers=api_auth(ALIMENTACION)
    )
    cuerpo = assert_error(resp, 400)
    assert "cantidad" in cuerpo["error"]["detalles"]
    assert _datos_cupo(flask_app, cupo_id)[2] == 5


def test_crear_cupo_para_un_sector_inactivo_responde_400(flask_app, client, api_auth):
    """Verifica que no se puede crear un cupo para un sector inactivo."""
    inactivo = crear_sector(flask_app, "Sector inactivo", activo=False)
    resp = client.post("/api/quotas", json=_cuerpo(inactivo), headers=api_auth(ALIMENTACION))
    cuerpo = assert_error(resp, 400)
    assert "sector_id" in cuerpo["error"]["detalles"]
    assert _contar_cupos(flask_app) == 0
    assert _auditorias_de_cupos(flask_app) == 0


def test_modificar_un_cupo_hacia_un_sector_inactivo_responde_400(flask_app, client, api_auth):
    """Verifica que PUT no permite pasar un cupo a un sector inactivo."""
    activo = crear_sector(flask_app, "Sector activo")
    inactivo = crear_sector(flask_app, "Sector inactivo", activo=False)
    cupo_id = crear_cupo(flask_app, activo, "Almuerzo", 5)
    antes = _datos_cupo(flask_app, cupo_id)
    resp = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(inactivo, cantidad=5), headers=api_auth(ALIMENTACION))
    cuerpo = assert_error(resp, 400)
    assert "sector_id" in cuerpo["error"]["detalles"]
    assert _datos_cupo(flask_app, cupo_id) == antes


def test_crear_un_cupo_duplicado_responde_409(flask_app, client, api_auth):
    """Verifica que no pueden coexistir dos cupos para el mismo sector y comida, y que el original no cambia."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    resp = client.post("/api/quotas", json=_cuerpo(sector, "almuerzo", 20), headers=api_auth(ALIMENTACION))
    assert_error(resp, 409)
    assert _contar_cupos(flask_app) == 1
    assert _datos_cupo(flask_app, cupo_id)[2] == 5
    assert _auditorias_de_cupos(flask_app) == 0


def test_se_puede_crear_cupo_si_cambia_la_comida_o_el_sector(flask_app, client, api_auth):
    """Verifica que el conflicto es solo por la combinación exacta de sector y comida."""
    uno = crear_sector(flask_app, "Sector 1")
    dos = crear_sector(flask_app, "Sector 2")
    crear_cupo(flask_app, uno, "Almuerzo", 5)
    headers = api_auth(ALIMENTACION)
    assert client.post("/api/quotas", json=_cuerpo(uno, "Cena"), headers=headers).status_code == 201
    assert client.post("/api/quotas", json=_cuerpo(dos, "Almuerzo"), headers=headers).status_code == 201
    assert _contar_cupos(flask_app) == 3


def test_modificar_un_cupo_hacia_la_combinacion_de_otro_responde_409(flask_app, client, api_auth):
    """Verifica que PUT no puede dejar dos cupos con el mismo sector y comida."""
    sector = crear_sector(flask_app, "Sector A")
    crear_cupo(flask_app, sector, "Almuerzo", 5)
    otro = crear_cupo(flask_app, sector, "Cena", 7)
    antes = _datos_cupo(flask_app, otro)
    resp = client.put(f"/api/quotas/{otro}", json=_cuerpo(sector, "Almuerzo", 9), headers=api_auth(ALIMENTACION))
    assert_error(resp, 409)
    assert _datos_cupo(flask_app, otro) == antes
    assert _auditorias_de_cupos(flask_app) == 0


def test_modificar_un_cupo_sin_cambiar_su_combinacion_no_es_conflicto(flask_app, client, api_auth):
    """Verifica que un cupo no entra en conflicto consigo mismo al modificarlo."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 5)
    resp = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Almuerzo", 6), headers=api_auth(ALIMENTACION))
    assert resp.status_code == 200


def test_modificar_un_cupo_no_altera_las_solicitudes_ya_registradas(flask_app, client, api_auth):
    """Verifica que cambiar un cupo no modifica la condición Regular o Excepción de pedidos existentes."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 2)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=2, excepciones=1)
    antes = _condiciones_de_solicitudes(flask_app)
    assert antes == ["Excepcion", "Regular", "Regular"]
    resp = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Almuerzo", 50), headers=api_auth(ALIMENTACION))
    assert resp.status_code == 200
    assert _condiciones_de_solicitudes(flask_app) == antes


def test_modificar_un_cupo_por_debajo_de_lo_entregado_responde_400(flask_app, client, api_auth):
    """Verifica que la cantidad no puede ser menor a las comidas regulares ya entregadas hoy."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 10)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=3)
    resp = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Almuerzo", 2), headers=api_auth(ALIMENTACION))
    cuerpo = assert_error(resp, 400)
    assert "3" in cuerpo["error"]["detalles"]["cantidad"]
    assert _datos_cupo(flask_app, cupo_id)[2] == 10
    assert _auditorias_de_cupos(flask_app) == 0


@pytest.mark.parametrize("cantidad", [3, 4])
def test_modificar_un_cupo_igual_o_por_encima_de_lo_entregado_se_permite(flask_app, client, api_auth, cantidad):
    """Verifica que una cantidad igual o mayor a lo entregado es válida."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 10)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=3)
    resp = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Almuerzo", cantidad), headers=api_auth(ALIMENTACION))
    assert resp.status_code == 200
    assert _datos_cupo(flask_app, cupo_id)[2] == cantidad


def test_las_excepciones_entregadas_no_cuentan_contra_el_cupo(flask_app, client, api_auth):
    """Verifica que solo las comidas regulares entregadas limitan la baja del cupo."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 10)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=2, excepciones=5)
    resp = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Almuerzo", 2), headers=api_auth(ALIMENTACION))
    assert resp.status_code == 200


def test_las_entregas_de_otras_fechas_no_cuentan(flask_app, client, api_auth):
    """Verifica que solo se consideran las entregas de pedidos de la fecha de hoy."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 10)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=4, fecha=fecha_actual() - timedelta(days=1))
    resp = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Almuerzo", 1), headers=api_auth(ALIMENTACION))
    assert resp.status_code == 200


def test_las_entregas_de_otro_sector_o_de_otra_comida_no_cuentan(flask_app, client, api_auth):
    """Verifica que lo entregado se calcula solo para el sector y la comida del cupo."""
    sector = crear_sector(flask_app, "Sector A")
    otro = crear_sector(flask_app, "Sector B")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 10)
    registrar_entregas(flask_app, otro, "Almuerzo", regulares=4)
    registrar_entregas(flask_app, sector, "Cena", regulares=4)
    resp = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Almuerzo", 1), headers=api_auth(ALIMENTACION))
    assert resp.status_code == 200


def test_lo_entregado_se_calcula_sobre_la_combinacion_resultante(flask_app, client, api_auth):
    """Verifica que al cambiar la comida de un cupo se valida contra lo entregado de la comida nueva."""
    sector = crear_sector(flask_app, "Sector A")
    cupo_id = crear_cupo(flask_app, sector, "Almuerzo", 10)
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=4)
    registrar_entregas(flask_app, sector, "Cena", regulares=3)
    headers = api_auth(ALIMENTACION)
    rechazado = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Cena", 2), headers=headers)
    assert_error(rechazado, 400)
    aceptado = client.put(f"/api/quotas/{cupo_id}", json=_cuerpo(sector, "Cena", 3), headers=headers)
    assert aceptado.status_code == 200


def test_crear_un_cupo_no_se_valida_contra_lo_entregado(flask_app, client, api_auth):
    """Verifica que la regla de lo entregado aplica solo al modificar, no al crear."""
    sector = crear_sector(flask_app, "Sector A")
    registrar_entregas(flask_app, sector, "Almuerzo", regulares=5)
    resp = client.post("/api/quotas", json=_cuerpo(sector, "Almuerzo", 1), headers=api_auth(ALIMENTACION))
    assert resp.status_code == 201