"""Pruebas del panel administrativo de cupos."""
from app.database.models import FoodType, Quota, Sector
from app.extensions import db


def _crear_sector(flask_app, nombre):
    with flask_app.app_context():
        sector = Sector(nombre=nombre)
        db.session.add(sector)
        db.session.commit()
        return sector.id


def _id_comida(flask_app, nombre):
    with flask_app.app_context():
        return FoodType.query.filter_by(nombre=nombre).one().id


def test_admin_crea_y_edita_cupos_desde_el_panel(
    flask_app, client, make_user, login, email_de
):
    sector_id = _crear_sector(flask_app, "Sector cupos web")
    admin_id = make_user("Administrador")
    assert login(email_de(admin_id)).status_code == 302

    listado = client.get("/cupos/")
    assert listado.status_code == 200
    assert "Cupos por sector" in listado.get_data(as_text=True)
    assert "Configurar cupo" in listado.get_data(as_text=True)
    assert 'href="/cupos/"' in listado.get_data(as_text=True)
    assert "Cupos" in listado.get_data(as_text=True)

    creado = client.post(
        "/cupos/nuevo",
        data={
            "sector_id": str(sector_id),
            "tipo_comida_id": str(_id_comida(flask_app, "Almuerzo")),
            "cantidad": "2",
        },
        follow_redirects=True,
    )
    assert creado.status_code == 200
    assert "Cupo creado correctamente." in creado.get_data(as_text=True)

    with flask_app.app_context():
        cupo = db.session.scalar(
            db.select(Quota).where(Quota.sector_id == sector_id)
        )
        cupo_id = cupo.id
        assert cupo.cantidad == 2

    actualizado = client.post(
        f"/cupos/{cupo_id}/editar",
        data={
            "sector_id": str(sector_id),
            "tipo_comida_id": str(_id_comida(flask_app, "Almuerzo")),
            "cantidad": "5",
        },
        follow_redirects=True,
    )
    assert actualizado.status_code == 200
    assert "Cupo actualizado correctamente." in actualizado.get_data(as_text=True)
    with flask_app.app_context():
        assert db.session.get(Quota, cupo_id).cantidad == 5


def test_formulario_rechaza_cupos_duplicados(
    flask_app, client, make_user, login, email_de
):
    sector_id = _crear_sector(flask_app, "Sector cupo duplicado")
    admin_id = make_user("Administrador")
    assert login(email_de(admin_id)).status_code == 302
    datos = {
        "sector_id": str(sector_id),
        "tipo_comida_id": str(_id_comida(flask_app, "Almuerzo")),
        "cantidad": "2",
    }

    assert client.post("/cupos/nuevo", data=datos).status_code == 302
    duplicado = client.post("/cupos/nuevo", data=datos)

    assert duplicado.status_code == 200
    assert "Ya existe un cupo para ese sector y tipo de comida." in (
        duplicado.get_data(as_text=True)
    )
    with flask_app.app_context():
        assert db.session.scalar(
            db.select(db.func.count(Quota.id)).where(
                Quota.sector_id == sector_id
            )
        ) == 1


def test_cupo_web_solo_es_accesible_al_administrador(
    client, make_user, login, email_de
):
    servicio_id = make_user("Servicio de Alimentacion")
    assert login(email_de(servicio_id)).status_code == 302
    assert client.get("/cupos/").status_code == 403
    assert client.get("/cupos/nuevo").status_code == 403


def test_panel_de_cupos_es_solo_para_administrador(
    client, make_user, login, email_de
):
    jefe_id = make_user("Jefe de Servicio")
    assert login(email_de(jefe_id)).status_code == 302
    assert client.get("/cupos/").status_code == 403
    assert client.get("/cupos/nuevo").status_code == 403
