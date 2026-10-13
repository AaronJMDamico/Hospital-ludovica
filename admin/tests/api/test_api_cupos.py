"""Consultas y gestión de cupos por la API."""
import pytest
from datetime import date

from app.database.models import (
    Authorization,
    AuthorizationDetail,
    Configuration,
    Delivery,
    DeliveryDetail,
    FoodType,
    MenuType,
    OperationHistory,
    Permission,
    Quota,
    Request,
    RequestCondition,
    RequestDetail,
    RequestState,
    Role,
    RolePermission,
    Staff,
    StaffType,
    User,
)
from app.extensions import db
from app.services.api.quotas import (
    cantidad_de_cupo,
    consulta_cupos,
    cupos_de_sector,
    obtener_cupo,
)
from app.database.seeds import seed_permisos, seed_rol_permisos
from tests.api.api_helpers import api_auth, assert_error, bearer, crear_sector
from tests.api.cupos_helpers import comida_id, crear_cupo


def _listar(client, headers, **parametros):
    return client.get("/api/quotas", headers=headers, query_string=parametros)


def _claves(response):
    return [
        (item["sector"]["nombre"], item["comida"])
        for item in response.get_json()["items"]
    ]


@pytest.mark.parametrize(
    "rol, codigo",
    [
        ("Administrador", 400),
        ("Jefe de Servicio", 403),
        ("Servicio de Alimentacion", 400),
        ("Sector Comedor", 403),
    ],
)
def test_escrituras_rechazadas_no_modifican_cupos(
    flask_app, client, api_auth, rol, codigo
):
    """Sin permiso o con datos inválidos, el POST y el PUT no crean ni cambian nada."""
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
    ).status_code == codigo
    assert client.put(
        f"/api/quotas/{cupo_id}",
        json={"sector_id": sector_id, "comida": "Almuerzo", "cantidad": 8},
        headers=headers,
    ).status_code == codigo

    with flask_app.app_context():
        assert db.session.scalar(db.select(db.func.count(Quota.id))) == 1
        assert db.session.get(Quota, cupo_id).cantidad == 5
        assert Permission.query.filter(
            Permission.nombre.in_(("cupo_new", "cupo_update"))
        ).count() == 2
        assert Permission.query.filter_by(nombre="cupo_destroy").count() == 0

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
    ).status_code == 403


def test_seed_conserva_escritura_y_elimina_cupo_destroy(
    flask_app, make_user
):
    """Tras sembrar, cupo_new y cupo_update existen y cupo_destroy no."""
    admin_id = make_user("Administrador")
    service_id = make_user("Servicio de Alimentacion")
    with flask_app.app_context():
        admin = db.session.get(User, admin_id)
        service = db.session.get(User, service_id)
        for permiso in Permission.query.filter(
            Permission.nombre.in_(("cupo_new", "cupo_update"))
        ).all():
            db.session.delete(permiso)
        obsoleto = Permission(nombre="cupo_destroy")
        db.session.add(obsoleto)
        db.session.flush()
        db.session.add_all([
            RolePermission(rol_id=admin.rol_id, permiso_id=obsoleto.id),
            RolePermission(rol_id=service.rol_id, permiso_id=obsoleto.id),
        ])
        db.session.commit()

        seed_permisos()

        assert Permission.query.filter_by(nombre="cupo_destroy").count() == 0
        assert Permission.query.filter(
            Permission.nombre.in_(("cupo_new", "cupo_update"))
        ).count() == 2
        assert RolePermission.query.join(Permission).filter(
            Permission.nombre == "cupo_destroy"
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


def _post(client, headers, **kwargs):
    return client.post("/api/quotas", headers=headers, **kwargs)


def _entregar_hoy(flask_app, usuario_id, sector_id, comida, dnis, condicion="Regular"):
    """Pedido de hoy con solicitudes entregadas; devuelve los ids de detalle."""
    with flask_app.app_context():
        tipo_comida = FoodType.query.filter_by(nombre=comida).one()
        fijo = StaffType.query.filter_by(nombre="Personal Fijo").one()
        general = MenuType.query.filter_by(nombre="General").one()
        condicion_obj = RequestCondition.query.filter_by(nombre=condicion).one()
        pedido = db.session.scalar(db.select(Request).where(
            Request.fecha == date.today(), Request.sector_id == sector_id))
        if pedido is None:
            estado = RequestState.query.filter_by(nombre="Autorizado").one()
            pedido = Request(
                fecha=date.today(), sector_id=sector_id,
                estado_pedido_id=estado.id, creado_por_id=usuario_id,
            )
            db.session.add(pedido)
            db.session.flush()
        autorizacion = db.session.scalar(db.select(Authorization).where(
            Authorization.pedido_id == pedido.id))
        if autorizacion is None:
            autorizacion = Authorization(pedido_id=pedido.id, usuario_id=usuario_id)
            db.session.add(autorizacion)
            db.session.flush()
        personas = []
        for dni in dnis:
            persona = Staff(
                dni=dni, nombre="Nombre", apellido="Apellido",
                tipo_personal_id=fijo.id, tipo_menu_id=general.id,
                sector_id=sector_id,
            )
            db.session.add(persona)
            db.session.flush()
            personas.append(persona)
        entrega = Delivery(usuario_id=usuario_id, responsable_id=personas[0].id)
        db.session.add(entrega)
        db.session.flush()
        detalles = []
        for persona in personas:
            detalle = RequestDetail(
                pedido_id=pedido.id, tipo_comida_id=tipo_comida.id,
                persona_id=persona.id, tipo_menu_id=general.id,
                condicion_id=condicion_obj.id,
            )
            db.session.add(detalle)
            db.session.flush()
            autorizada = AuthorizationDetail(
                autorizacion_id=autorizacion.id,
                pedido_detalle_id=detalle.id, autorizada=True,
            )
            db.session.add(autorizada)
            db.session.flush()
            db.session.add(DeliveryDetail(
                entrega_id=entrega.id,
                autorizacion_detalle_id=autorizada.id,
                tipo_menu_id=general.id,
            ))
            detalles.append(detalle.id)
        db.session.commit()
        return detalles


def _condiciones(flask_app, detalle_ids):
    """Condición actual de cada solicitud, por id de detalle."""
    with flask_app.app_context():
        filas = db.session.scalars(db.select(RequestDetail).where(
            RequestDetail.id.in_(detalle_ids))).all()
        return {fila.id: fila.condicion.nombre for fila in filas}


def _auditoria(flask_app, cupo_id, accion):
    """Único registro de auditoría de esa acción sobre el cupo."""
    with flask_app.app_context():
        fila = OperationHistory.query.filter_by(
            entidad="cupo", entidad_id=cupo_id, accion=accion).one()
        return fila.usuario_id, fila.detalle


@pytest.mark.parametrize("headers", [{}, bearer("inventado")])
def test_post_sin_token_valido_401(client, headers):
    """Sin token o con uno inventado, el POST responde 401."""
    assert_error(_post(
        client, headers,
        json={"sector": 1, "comida": "Almuerzo", "cantidad": 5},
    ), 401)


@pytest.mark.parametrize("rol", ["Jefe de Servicio", "Sector Comedor"])
def test_post_sin_permiso_403(flask_app, client, api_auth, rol):
    """Jefe y Comedor no crean cupos aunque los datos sean válidos."""
    sector_id = crear_sector(flask_app, "Sector solo lectura")
    headers = api_auth(
        rol, sector_id=sector_id if rol == "Jefe de Servicio" else None)
    assert_error(_post(
        client, headers,
        json={"sector": sector_id, "comida": "Almuerzo", "cantidad": 5},
    ), 403)
    with flask_app.app_context():
        assert Quota.query.count() == 0


def test_post_crea_cupo_201(flask_app, client, api_auth):
    """Servicio crea el cupo: respuesta completa y fila persistida."""
    sector_id = crear_sector(flask_app, "Sector nuevo cupo")
    headers = api_auth("Servicio de Alimentacion")
    resp = _post(
        client, headers,
        json={"sector": sector_id, "comida": "Almuerzo", "cantidad": 5},
    )
    assert resp.status_code == 201
    cuerpo = resp.get_json()
    assert cuerpo["sector"] == {"id": sector_id, "nombre": "Sector nuevo cupo"}
    assert cuerpo["comida"] == "Almuerzo"
    assert cuerpo["cantidad"] == 5
    assert isinstance(cuerpo["id"], int)
    assert cuerpo["fecha_creacion"].endswith("Z")
    assert cuerpo["fecha_modificacion"] is None
    with flask_app.app_context():
        cupo = Quota.query.one()
        assert cupo.sector_id == sector_id
        assert cupo.tipo_comida.nombre == "Almuerzo"
        assert cupo.cantidad == 5


@pytest.mark.parametrize("args,campo", [
    ({"json": {"comida": "Almuerzo", "cantidad": 5}}, "sector"),
    ({"json": {"sector": True, "comida": "Almuerzo", "cantidad": 5}}, "sector"),
    ({"json": {"sector": "5", "comida": "Almuerzo", "cantidad": 5}}, "sector"),
    ({"json": {"sector": 0, "comida": "Almuerzo", "cantidad": 5}}, "sector"),
    ({"json": {"sector": 999, "cantidad": 5}}, "comida"),
    ({"json": {"sector": 999, "comida": "Brunch", "cantidad": 5}}, "comida"),
    ({"json": {"sector": 999, "comida": "Almuerzo"}}, "cantidad"),
    ({"json": {"sector": 999, "comida": "Almuerzo", "cantidad": True}}, "cantidad"),
    ({"json": {"sector": 999, "comida": "Almuerzo", "cantidad": "5"}}, "cantidad"),
    ({"json": {"sector": 999, "comida": "Almuerzo", "cantidad": 5.5}}, "cantidad"),
    ({"json": {"sector": 999, "comida": "Almuerzo", "cantidad": 0}}, "cantidad"),
    ({"json": {"sector": 999, "comida": "Almuerzo", "cantidad": -3}}, "cantidad"),
    ({"json": []}, "cuerpo"),
    ({"data": "{roto", "content_type": "application/json"}, "cuerpo"),
    ({"data": "texto", "content_type": "text/plain"}, "cuerpo"),
])
def test_post_validacion_400(client, api_auth, args, campo):
    """Cada dato inválido responde 400 e indica el campo en detalles."""
    cuerpo = assert_error(
        _post(client, api_auth("Servicio de Alimentacion"), **args), 400)
    assert campo in cuerpo["error"]["detalles"]


def test_post_sector_inexistente_o_inactivo_400(flask_app, client, api_auth):
    """Un sector que no existe o está inactivo responde 400."""
    headers = api_auth("Servicio de Alimentacion")
    cuerpo = assert_error(_post(
        client, headers,
        json={"sector": 999999, "comida": "Almuerzo", "cantidad": 5},
    ), 400)
    assert "sector" in cuerpo["error"]["detalles"]
    inactivo_id = crear_sector(flask_app, "Sector inactivo", activo=False)
    cuerpo = assert_error(_post(
        client, headers,
        json={"sector": inactivo_id, "comida": "Almuerzo", "cantidad": 5},
    ), 400)
    assert "sector" in cuerpo["error"]["detalles"]


def test_post_duplicado_409(flask_app, client, api_auth):
    """Un segundo cupo para el mismo sector y comida responde 409."""
    sector_id = crear_sector(flask_app, "Sector duplicado")
    crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    headers = api_auth("Servicio de Alimentacion")
    assert_error(_post(
        client, headers,
        json={"sector": sector_id, "comida": "Almuerzo", "cantidad": 9},
    ), 409)
    with flask_app.app_context():
        assert Quota.query.count() == 1
        assert Quota.query.one().cantidad == 5


def test_post_registra_auditoria(flask_app, client, api_auth):
    """El alta deja un registro de auditoría con el usuario que la hizo."""
    sector_id = crear_sector(flask_app, "Sector auditado")
    headers = api_auth("Servicio de Alimentacion", email="audita-crear@test.com")
    cupo_id = _post(
        client, headers,
        json={"sector": sector_id, "comida": "Cena", "cantidad": 4},
    ).get_json()["id"]
    usuario_id, detalle = _auditoria(flask_app, cupo_id, "crear")
    with flask_app.app_context():
        assert usuario_id == User.find_by_email("audita-crear@test.com").id
    assert detalle["cantidad"] == 4


def test_put_401_403_404(flask_app, client, api_auth):
    """Sin token 401, sin permiso 403 y con id inexistente 404."""
    sector_id = crear_sector(flask_app, "Sector put acceso")
    cupo_id = crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    bueno = {"sector": sector_id, "comida": "Almuerzo", "cantidad": 6}
    assert_error(client.put(f"/api/quotas/{cupo_id}", json=bueno), 401)
    for rol in ("Jefe de Servicio", "Sector Comedor"):
        headers = api_auth(
            rol, sector_id=sector_id if rol == "Jefe de Servicio" else None)
        assert_error(
            client.put(f"/api/quotas/{cupo_id}", json=bueno, headers=headers), 403)
    assert_error(client.put(
        "/api/quotas/999999", json=bueno,
        headers=api_auth("Servicio de Alimentacion")), 404)


def test_put_actualiza_200(flask_app, client, api_auth):
    """El PUT reemplaza los valores y el cambio queda persistido."""
    sector_id = crear_sector(flask_app, "Sector put")
    cupo_id = crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    headers = api_auth("Servicio de Alimentacion")
    resp = client.put(
        f"/api/quotas/{cupo_id}",
        json={"sector": sector_id, "comida": "Cena", "cantidad": 7},
        headers=headers,
    )
    assert resp.status_code == 200
    cuerpo = resp.get_json()
    assert cuerpo["id"] == cupo_id
    assert cuerpo["comida"] == "Cena"
    assert cuerpo["cantidad"] == 7
    with flask_app.app_context():
        cupo = db.session.get(Quota, cupo_id)
        assert (cupo.sector_id, cupo.tipo_comida.nombre, cupo.cantidad) == (
            sector_id, "Cena", 7)


def test_put_validacion_y_sector_400(flask_app, client, api_auth):
    """Body inválido o sector inexistente o inactivo responde 400."""
    sector_id = crear_sector(flask_app, "Sector put valido")
    cupo_id = crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    inactivo_id = crear_sector(flask_app, "Sector put inactivo", activo=False)
    headers = api_auth("Servicio de Alimentacion")
    for cuerpo, campo in [
        ({"sector": sector_id, "comida": "Almuerzo", "cantidad": 0}, "cantidad"),
        ({"sector": 999999, "comida": "Almuerzo", "cantidad": 5}, "sector"),
        ({"sector": inactivo_id, "comida": "Almuerzo", "cantidad": 5}, "sector"),
    ]:
        detalles = assert_error(client.put(
            f"/api/quotas/{cupo_id}", json=cuerpo, headers=headers,
        ), 400)["error"]["detalles"]
        assert campo in detalles


def test_put_duplicado_409_y_misma_combinacion_200(flask_app, client, api_auth):
    """Chocar con otro cupo es 409; reenviar la propia combinación es 200."""
    sector_id = crear_sector(flask_app, "Sector choque")
    cupo_id = crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    crear_cupo(flask_app, sector_id, "Cena", 2)
    headers = api_auth("Servicio de Alimentacion")
    assert_error(client.put(
        f"/api/quotas/{cupo_id}",
        json={"sector": sector_id, "comida": "Cena", "cantidad": 9},
        headers=headers,
    ), 409)
    with flask_app.app_context():
        assert db.session.get(Quota, cupo_id).cantidad == 5
    resp = client.put(
        f"/api/quotas/{cupo_id}",
        json={"sector": sector_id, "comida": "Almuerzo", "cantidad": 9},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.get_json()["cantidad"] == 9


def test_put_rechaza_cantidad_menor_a_lo_entregado_hoy(
    flask_app, client, api_auth, make_user
):
    """Solo cuentan las Regulares entregadas hoy del sector y comida resultantes."""
    sector_id = crear_sector(flask_app, "Sector entregas")
    otro_id = crear_sector(flask_app, "Otro sector")
    cupo_id = crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    usuario_id = make_user("Servicio de Alimentacion", email="entregas@test.com")
    _entregar_hoy(flask_app, usuario_id, sector_id, "Almuerzo", ["91000001", "91000002"])
    _entregar_hoy(flask_app, usuario_id, sector_id, "Almuerzo", ["91000003"],
                   condicion="Excepcion")
    headers = api_auth("Servicio de Alimentacion")
    cuerpo = assert_error(client.put(
        f"/api/quotas/{cupo_id}",
        json={"sector": sector_id, "comida": "Almuerzo", "cantidad": 1},
        headers=headers,
    ), 400)
    assert "cantidad" in cuerpo["error"]["detalles"]
    assert client.put(
        f"/api/quotas/{cupo_id}",
        json={"sector": sector_id, "comida": "Almuerzo", "cantidad": 2},
        headers=headers,
    ).status_code == 200
    assert client.put(
        f"/api/quotas/{cupo_id}",
        json={"sector": otro_id, "comida": "Cena", "cantidad": 1},
        headers=headers,
    ).status_code == 200


def test_put_no_altera_condiciones_registradas(
    flask_app, client, api_auth, make_user
):
    """Bajar o subir el cupo no cambia Regular ni Excepción ya guardadas."""
    sector_id = crear_sector(flask_app, "Sector sin retroactividad")
    cupo_id = crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    usuario_id = make_user("Servicio de Alimentacion", email="retro@test.com")
    detalles = _entregar_hoy(
        flask_app, usuario_id, sector_id, "Almuerzo", ["92000001", "92000002"])
    antes = _condiciones(flask_app, detalles)
    headers = api_auth("Servicio de Alimentacion")
    for cantidad in (2, 10):
        assert client.put(
            f"/api/quotas/{cupo_id}",
            json={"sector": sector_id, "comida": "Almuerzo", "cantidad": cantidad},
            headers=headers,
        ).status_code == 200
        assert _condiciones(flask_app, detalles) == antes
    with flask_app.app_context():
        assert db.session.get(Quota, cupo_id).cantidad == 10


def test_put_registra_auditoria(flask_app, client, api_auth):
    """La modificación deja un registro de auditoría con el usuario que la hizo."""
    sector_id = crear_sector(flask_app, "Sector auditado put")
    cupo_id = crear_cupo(flask_app, sector_id, "Almuerzo", 5)
    headers = api_auth("Servicio de Alimentacion", email="audita-put@test.com")
    assert client.put(
        f"/api/quotas/{cupo_id}",
        json={"sector": sector_id, "comida": "Almuerzo", "cantidad": 6},
        headers=headers,
    ).status_code == 200
    usuario_id, detalle = _auditoria(flask_app, cupo_id, "actualizar")
    with flask_app.app_context():
        assert usuario_id == User.find_by_email("audita-put@test.com").id
    assert detalle["cantidad"] == 6


def test_permisos_cupo_escritura_solo_alimentacion(flask_app):
    """Tras resembrar, solo Alimentación (y Administrador) escriben cupos."""
    with flask_app.app_context():
        total = RolePermission.query.count()
        seed_permisos()
        seed_rol_permisos()
        assert RolePermission.query.count() == total
        roles = {
            rol.nombre: {vinculo.permiso.nombre for vinculo in rol.permisos}
            for rol in Role.query.all()
        }
    assert {"cupo_new", "cupo_update"} <= roles["Servicio de Alimentacion"]
    assert {"cupo_new", "cupo_update"} <= roles["Administrador"]
    assert not ({"cupo_new", "cupo_update"} & roles["Jefe de Servicio"])
    assert not ({"cupo_new", "cupo_update"} & roles["Sector Comedor"])
