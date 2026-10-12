"""Pruebas de GET /api/authorized-meals y GET /api/authorized-meals/<id>."""
from datetime import date

from app.database.models import (
    Authorization,
    AuthorizationDetail,
    Delivery,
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

FECHA = date(2026, 10, 12)


def _obtener(modelo, **filtros):
    """Devuelve la fila que cumple ``filtros`` o la crea."""
    fila = db.session.scalars(db.select(modelo).filter_by(**filtros)).first()
    if fila is None:
        fila = modelo(**filtros)
        db.session.add(fila)
        db.session.flush()
    return fila


def _crear_comida(sector="Quirofano", dni="30111222", fecha=FECHA,
                  estado="Autorizado", autorizada=True, comida="Almuerzo"):
    """Crea una solicitud nominada completa y devuelve su AuthorizationDetail."""
    sector_obj = _obtener(Sector, nombre=sector)
    tipo_personal = _obtener(StaffType, nombre="Personal Fijo")
    menu = _obtener(MenuType, nombre="General")
    tipo_comida = _obtener(FoodType, nombre=comida)
    estado_obj = _obtener(RequestState, nombre=estado)
    condicion = _obtener(RequestCondition, nombre="Regular")
    rol = _obtener(Role, nombre="Servicio de Alimentacion")

    email = f"op{dni}@test.com"
    usuario = User.find_by_email(email)
    if usuario is None:
        usuario = User.create(
            email=email, nombre="Op", apellido="Test", dni=f"9{dni}",
            password="x", rol_id=rol.id)
    persona = _obtener(
        Staff, dni=dni, nombre="Ana", apellido="Pérez",
        tipo_personal_id=tipo_personal.id, tipo_menu_id=menu.id,
        sector_id=sector_obj.id)

    pedido = Request(fecha=fecha, sector_id=sector_obj.id,
                     estado_pedido_id=estado_obj.id, creado_por_id=usuario.id)
    db.session.add(pedido)
    db.session.flush()
    detalle = RequestDetail(
        pedido_id=pedido.id, tipo_comida_id=tipo_comida.id,
        persona_id=persona.id, tipo_menu_id=menu.id, condicion_id=condicion.id)
    db.session.add(detalle)
    autorizacion = Authorization(pedido_id=pedido.id, usuario_id=usuario.id)
    db.session.add(autorizacion)
    db.session.flush()
    aut_detalle = AuthorizationDetail(
        autorizacion_id=autorizacion.id, pedido_detalle_id=detalle.id,
        autorizada=autorizada)
    db.session.add(aut_detalle)
    db.session.commit()
    return aut_detalle


def _marcar_entregada(aut_detalle):
    """Registra una entrega para la comida y devuelve el id de la entrega."""
    persona_id = aut_detalle.pedido_detalle.persona_id
    entrega = Delivery(usuario_id=aut_detalle.autorizacion.usuario_id,
                       responsable_id=persona_id)
    db.session.add(entrega)
    db.session.flush()
    db.session.add(DeliveryDetail(
        entrega_id=entrega.id, autorizacion_detalle_id=aut_detalle.id,
        tipo_menu_id=aut_detalle.pedido_detalle.tipo_menu_id))
    db.session.commit()
    return entrega.id


# --------------------------- GET /api/authorized-meals ---------------------------

def test_listar_sin_token_devuelve_401(client):
    respuesta = client.get("/api/authorized-meals?fecha=2026-10-12")
    assert respuesta.status_code == 401


def test_un_jefe_de_servicio_no_puede_consultar_comidas_autorizadas(client, api_auth):
    headers = api_auth("Jefe de Servicio")
    respuesta = client.get("/api/authorized-meals?fecha=2026-10-12",
                           headers=headers)
    assert respuesta.status_code == 403


def test_listar_sin_filtros_devuelve_400(client, api_auth):
    headers = api_auth("Sector Comedor")
    respuesta = client.get("/api/authorized-meals", headers=headers)
    assert respuesta.status_code == 400
    assert respuesta.get_json()["error"]["codigo"] == 400


def test_listar_con_fecha_invalida_devuelve_400(client, api_auth):
    headers = api_auth("Sector Comedor")
    respuesta = client.get("/api/authorized-meals?fecha=12-10-2026",
                           headers=headers)
    assert respuesta.status_code == 400


def test_listar_con_dni_no_numerico_devuelve_400(client, api_auth):
    headers = api_auth("Sector Comedor")
    respuesta = client.get("/api/authorized-meals?dni=abc", headers=headers)
    assert respuesta.status_code == 400


def test_una_comida_sin_entrega_figura_como_no_entregada(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        _crear_comida()
    respuesta = client.get("/api/authorized-meals?fecha=2026-10-12",
                           headers=headers)
    assert respuesta.status_code == 200
    cuerpo = respuesta.get_json()
    assert cuerpo["total"] == 1
    item = cuerpo["items"][0]
    assert item["entregada"] is False
    assert item["entrega_id"] is None
    assert item["persona"]["dni"] == "30111222"
    assert item["tipo_comida"]["nombre"] == "Almuerzo"


def test_una_comida_con_entrega_figura_como_entregada(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        entrega_id = _marcar_entregada(_crear_comida())
    respuesta = client.get("/api/authorized-meals?fecha=2026-10-12",
                           headers=headers)
    item = respuesta.get_json()["items"][0]
    assert item["entregada"] is True
    assert item["entrega_id"] == entrega_id


def test_una_solicitud_no_autorizada_no_aparece(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        _crear_comida(autorizada=False)
    respuesta = client.get("/api/authorized-meals?fecha=2026-10-12",
                           headers=headers)
    assert respuesta.get_json()["total"] == 0


def test_un_pedido_rechazado_no_aparece(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        _crear_comida(estado="Rechazado")
    respuesta = client.get("/api/authorized-meals?fecha=2026-10-12",
                           headers=headers)
    assert respuesta.get_json()["total"] == 0


def test_un_pedido_confirmado_sin_autorizar_no_aparece(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        _crear_comida(estado="Confirmado")
    respuesta = client.get("/api/authorized-meals?fecha=2026-10-12",
                           headers=headers)
    assert respuesta.get_json()["total"] == 0


def test_filtrar_por_dni_devuelve_solo_esa_persona(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        _crear_comida(sector="Quirofano", dni="30111222")
        _crear_comida(sector="Rayos", dni="40999888")
    respuesta = client.get("/api/authorized-meals?dni=40999888",
                           headers=headers)
    cuerpo = respuesta.get_json()
    assert cuerpo["total"] == 1
    assert cuerpo["items"][0]["persona"]["dni"] == "40999888"


def test_filtrar_por_fecha_excluye_otras_fechas(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        _crear_comida(fecha=date(2026, 10, 13))
    respuesta = client.get("/api/authorized-meals?fecha=2026-10-12",
                           headers=headers)
    assert respuesta.get_json()["total"] == 0


def test_servicio_de_alimentacion_tambien_puede_consultar(client, flask_app, api_auth):
    headers = api_auth("Servicio de Alimentacion")
    with flask_app.app_context():
        _crear_comida()
    respuesta = client.get("/api/authorized-meals?fecha=2026-10-12",
                           headers=headers)
    assert respuesta.status_code == 200


# ----------------------- GET /api/authorized-meals/<person_id> -----------------------

def test_persona_inexistente_devuelve_404(client, api_auth):
    headers = api_auth("Sector Comedor")
    respuesta = client.get("/api/authorized-meals/99999", headers=headers)
    assert respuesta.status_code == 404


def test_comidas_de_persona_con_fecha_invalida_devuelve_400(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        persona_id = _crear_comida().pedido_detalle.persona_id
    respuesta = client.get(f"/api/authorized-meals/{persona_id}?fecha=hoy",
                           headers=headers)
    assert respuesta.status_code == 400


def test_comidas_de_persona_devuelve_sus_comidas_y_estado(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        aut = _crear_comida()
        persona_id = aut.pedido_detalle.persona_id
        _marcar_entregada(aut)
    respuesta = client.get(
        f"/api/authorized-meals/{persona_id}?fecha=2026-10-12", headers=headers)
    assert respuesta.status_code == 200
    cuerpo = respuesta.get_json()
    assert cuerpo["persona"]["id"] == persona_id
    assert cuerpo["total"] == 1
    assert cuerpo["items"][0]["entregada"] is True


def test_comidas_de_persona_usa_la_fecha_de_hoy_por_defecto(client, flask_app, api_auth):
    headers = api_auth("Sector Comedor")
    with flask_app.app_context():
        persona_id = _crear_comida(fecha=date.today()).pedido_detalle.persona_id
    respuesta = client.get(f"/api/authorized-meals/{persona_id}",
                           headers=headers)
    cuerpo = respuesta.get_json()
    assert cuerpo["fecha"] == date.today().isoformat()
    assert cuerpo["total"] == 1


def test_un_jefe_de_servicio_no_puede_ver_comidas_de_una_persona(client, api_auth):
    headers = api_auth("Jefe de Servicio")
    respuesta = client.get("/api/authorized-meals/1", headers=headers)
    assert respuesta.status_code == 403

def test_servicio_de_alimentacion_puede_ver_comidas_de_una_persona(client, flask_app, api_auth):
    headers = api_auth("Servicio de Alimentacion")
    with flask_app.app_context():
        persona_id = _crear_comida().pedido_detalle.persona_id
    respuesta = client.get(
        f"/api/authorized-meals/{persona_id}?fecha=2026-10-12", headers=headers)
    assert respuesta.status_code == 200