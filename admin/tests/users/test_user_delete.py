from datetime import date

from app.database.models import (
    Authorization,
    Delivery,
    OperationHistory,
    Request,
    RequestState,
    Sector,
    Staff,
    StaffType,
    MenuType,
    User,
)
from app.extensions import db
from tests.constantes import ADMIN_EMAIL


def _authenticate(flask_app, client, email=ADMIN_EMAIL):
    flask_app.config["WTF_CSRF_ENABLED"] = False
    with flask_app.app_context():
        user_id = User.find_by_email(email).id
    with client.session_transaction() as session:
        session["user_id"] = user_id


def test_admin_can_delete_user_without_operations(flask_app, client, make_user):
    user_id = make_user("Sector Comedor")
    _authenticate(flask_app, client)

    response = client.post(f"/usuarios/{user_id}/eliminar")

    assert response.status_code == 302
    with flask_app.app_context():
        assert db.session.get(User, user_id) is None


def test_user_list_has_styled_delete_modal(flask_app, client, make_user):
    user_id = make_user("Sector Comedor")
    _authenticate(flask_app, client)

    response = client.get("/usuarios/")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'id="user-delete-modal"' in html
    assert 'id="user-delete-title" tabindex="-1"' in html
    assert 'data-delete-url="/usuarios/' + str(user_id) + '/eliminar"' in html
    assert "js/user/user_delete_modal.js" in html
    assert "Esta acción no se puede deshacer" in html
    assert "bg-red-700" in html
    assert "onsubmit=\"return confirm(" not in html


def test_delete_is_blocked_when_user_has_operational_records(
    flask_app, client, make_user
):
    user_id = make_user("Sector Comedor")
    with flask_app.app_context():
        sector = Sector.query.filter_by(activo=True).first()
        state = RequestState.query.first()
        staff_type = StaffType.query.first()
        menu_type = MenuType.query.first()
        staff = Staff(
            dni="99887766",
            nombre="Personal",
            apellido="Asociado",
            tipo_personal_id=staff_type.id,
            tipo_menu_id=menu_type.id,
            sector_id=sector.id,
        )
        db.session.add(staff)
        db.session.flush()
        request = Request(
            fecha=date.today(),
            sector_id=sector.id,
            estado_pedido_id=state.id,
            creado_por_id=user_id,
            modificado_por_id=user_id,
        )
        db.session.add(request)
        db.session.flush()
        db.session.add(
            Authorization(pedido_id=request.id, usuario_id=user_id)
        )
        db.session.add(
            Delivery(usuario_id=user_id, responsable_id=staff.id)
        )
        db.session.add(
            OperationHistory(
                usuario_id=user_id,
                entidad="usuario",
                entidad_id=user_id,
                accion="actualizar",
            )
        )
        db.session.commit()

    _authenticate(flask_app, client)
    response = client.post(
        f"/usuarios/{user_id}/eliminar",
        follow_redirects=True,
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "pedidos creados" in html
    assert "pedidos modificados" in html
    assert "autorizaciones" in html
    assert "entregas" in html
    assert "operaciones de auditoría" in html
    assert "Debe desactivarlo" in html
    with flask_app.app_context():
        assert db.session.get(User, user_id) is not None


def test_delete_is_blocked_when_user_has_linked_staff_record(
    flask_app, client, make_user
):
    user_id = make_user("Sector Comedor")
    with flask_app.app_context():
        sector = Sector.query.filter_by(activo=True).first()
        staff_type = StaffType.query.first()
        menu_type = MenuType.query.first()
        staff = Staff(
            dni="88776655",
            nombre="Personal",
            apellido="Vinculado",
            tipo_personal_id=staff_type.id,
            tipo_menu_id=menu_type.id,
            sector_id=sector.id,
            usuario_id=user_id,
        )
        db.session.add(staff)
        db.session.commit()

    _authenticate(flask_app, client)
    response = client.post(
        f"/usuarios/{user_id}/eliminar",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "registro de personal vinculado" in response.get_data(as_text=True)
    assert "Debe desactivarlo" in response.get_data(as_text=True)
    with flask_app.app_context():
        assert db.session.get(User, user_id) is not None


def test_last_active_admin_cannot_be_deleted(flask_app, client):
    _authenticate(flask_app, client)
    with flask_app.app_context():
        admin_id = User.find_by_email(ADMIN_EMAIL).id

    response = client.post(
        f"/usuarios/{admin_id}/eliminar",
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "último Administrador activo" in response.get_data(as_text=True)
    with flask_app.app_context():
        assert db.session.get(User, admin_id) is not None


def test_user_without_admin_permission_cannot_delete(
    flask_app, client, make_user, email_de
):
    user_id = make_user("Sector Comedor")
    _authenticate(flask_app, client, email=email_de(user_id))

    response = client.post(f"/usuarios/{user_id}/eliminar")

    assert response.status_code == 403
    with flask_app.app_context():
        assert db.session.get(User, user_id) is not None
