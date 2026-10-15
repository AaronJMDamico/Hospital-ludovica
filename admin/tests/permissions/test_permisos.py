"""Matriz rol x permiso, a nivel de datos y a nivel HTTP."""
import pytest

from app.database.models import Permission, RolePermission, User
from app.database.seeds import PERMISOS_POR_ROL
from app.extensions import db

ROLES = ["Administrador", *PERMISOS_POR_ROL]
SOLO_ADMIN = [
    "rol_asignar", "usuario_bloquear", "usuario_index", "usuario_show",
    "usuario_new", "usuario_update", "usuario_destroy", "configuracion_update",
]
RUTAS_USUARIOS = [
    ("GET", "/usuarios/", "usuario_index"),
    ("GET", "/usuarios/nuevo", "usuario_new"),
    ("GET", "/usuarios/{id}", "usuario_show"),
    ("GET", "/usuarios/editar/{id}", "usuario_update"),
    ("POST", "/usuarios/{id}/eliminar", "usuario_destroy"),
    ("POST", "/usuarios/{id}/rol", "rol_asignar"),
    ("POST", "/usuarios/{id}/bloqueo", "usuario_bloquear"),
]
RUTAS = {
    "/usuarios/": "usuario_index",
    "/sectores/": "sector_index",
    "/admin/personal/": "personal_index",
    "/tipos-menu/": "tipo_menu_index",
    "/configuracion/": "configuracion_show",
}


def _permisos_esperados(rol, catalogo):
    return catalogo if rol == "Administrador" else set(PERMISOS_POR_ROL[rol])


@pytest.mark.parametrize("rol", ROLES)
def test_matriz_rol_permiso(flask_app, make_user, rol):
    """Cada rol tiene exactamente los permisos definidos, ni más ni menos."""
    uid = make_user(rol)
    with flask_app.app_context():
        catalogo = {p.nombre for p in Permission.query.all()}
        esperados = _permisos_esperados(rol, catalogo)
        user = db.session.get(User, uid)
        for permiso in catalogo:
            assert user.has_permission(permiso) == (permiso in esperados), (rol, permiso)


@pytest.mark.parametrize("rol", list(PERMISOS_POR_ROL))
@pytest.mark.parametrize("permiso", SOLO_ADMIN)
def test_permisos_exclusivos_del_administrador(flask_app, make_user, rol, permiso):
    """Ningún rol operativo recibe permisos de administración."""
    uid = make_user(rol)
    with flask_app.app_context():
        assert not db.session.get(User, uid).has_permission(permiso)


@pytest.mark.parametrize("rol", ROLES)
@pytest.mark.parametrize("ruta,permiso", RUTAS.items())
def test_rutas_http_segun_rol(flask_app, client, make_user, login, email_de, rol, ruta, permiso):
    """La ruta responde 200 con el permiso y 403 sin él.

    Excepción: el módulo web de sectores exige además rol Administrador
    (módulo 5 del enunciado), así que los operativos reciben 403 aunque
    tengan ``sector_index`` (lo usan solo en la API).
    """
    uid = make_user(rol)
    login(email_de(uid))
    with flask_app.app_context():
        catalogo = {p.nombre for p in Permission.query.all()}
    esperado = 200 if permiso in _permisos_esperados(rol, catalogo) else 403
    if ruta == "/sectores/" and rol != "Administrador":
        esperado = 403
    assert client.get(ruta).status_code == esperado


def test_jefe_no_entra_a_usuarios(client, make_user, login, email_de):
    """Caso fijo, independiente de los seeds."""
    login(email_de(make_user("Jefe de Servicio")))
    assert client.get("/usuarios/").status_code == 403


@pytest.mark.parametrize("rol", list(PERMISOS_POR_ROL))
@pytest.mark.parametrize("metodo,ruta,permiso", RUTAS_USUARIOS)
def test_rutas_usuarios_exigen_rol_administrador_aunque_tengan_permiso(
    flask_app, client, make_user, login, email_de, rol, metodo, ruta, permiso
):
    """Un permiso asignado por error no habilita el módulo a otro rol."""
    user_id = make_user(rol)
    with flask_app.app_context():
        user = db.session.get(User, user_id)
        permission = Permission.query.filter_by(nombre=permiso).one()
        db.session.add(
            RolePermission(rol_id=user.rol_id, permiso_id=permission.id)
        )
        db.session.commit()

    login(email_de(user_id))
    path = ruta.format(id=user_id)
    response = client.open(path, method=metodo)

    assert response.status_code == 403