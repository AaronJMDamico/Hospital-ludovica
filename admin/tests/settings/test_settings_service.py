"""Servicio de ajustes (10.1): defaults, validación, permisos y auditoría."""
import pytest

from app.database.models import Configuration, OperationHistory, User
from app.extensions import db
from app.services.settings.configuration import (
    DEFAULTS, AjustesError, AjustesPermisoError,
    actualizar_ajustes, obtener_ajustes,
)


def _actor(make_user, rol):
    return db.session.get(User, make_user(rol))


def test_defaults_coinciden_con_el_modelo():
    cols = Configuration.__table__.c
    for clave, default in DEFAULTS.items():
        assert cols[clave].default.arg == default, clave


def test_obtener_devuelve_la_fila_sembrada(flask_app):
    with flask_app.app_context():
        assert obtener_ajustes(
        ).items_por_pagina == DEFAULTS["items_por_pagina"]


def test_admin_actualiza_y_se_audita(flask_app, make_user):
    with flask_app.app_context():
        admin = _actor(make_user, "Administrador")
        actualizar_ajustes(
            admin, items_por_pagina=50, mensaje_mantenimiento="  Volvemos pronto  "
        )
        config = obtener_ajustes()
        assert config.items_por_pagina == 50
        assert config.mensaje_mantenimiento == "Volvemos pronto"
        registro = OperationHistory.query.filter_by(
            entidad="configuracion").one()
        assert registro.accion == "actualizar"
        assert registro.detalle["items_por_pagina"] == {
            "anterior": DEFAULTS["items_por_pagina"],
            "nuevo": 50,
        }
        assert registro.detalle["mensaje_mantenimiento"]["nuevo"] == "Volvemos pronto"


def test_sin_cambios_reales_no_audita(flask_app, make_user):
    with flask_app.app_context():
        admin = _actor(make_user, "Administrador")
        actualizar_ajustes(
            admin, items_por_pagina=DEFAULTS["items_por_pagina"])
        assert OperationHistory.query.count() == 0


@pytest.mark.parametrize(
    "rol", ["Jefe de Servicio", "Servicio de Alimentacion", "Sector Comedor"]
)
def test_roles_operativos_no_pueden_escribir(flask_app, make_user, rol):
    with flask_app.app_context():
        actor = _actor(make_user, rol)
        with pytest.raises(AjustesPermisoError):
            actualizar_ajustes(actor, items_por_pagina=10)
        assert obtener_ajustes(
        ).items_por_pagina == DEFAULTS["items_por_pagina"]


def test_sin_actor_se_rechaza(flask_app):
    with flask_app.app_context():
        with pytest.raises(AjustesPermisoError):
            actualizar_ajustes(None, items_por_pagina=10)


@pytest.mark.parametrize("cambios", [
    {"items_por_pagina": 0},
    {"items_por_pagina": 101},
    {"items_por_pagina": "10"},
    {"items_por_pagina": True},
    {"sitio_en_mantenimiento": "si"},
    {"sitio_en_mantenimiento": 1},
    {"mensaje_mantenimiento": "   "},
    {"mensaje_mantenimiento": "x" * 256},
    {"mensaje_mantenimiento": 123},
    {"clave_inventada": 1},
])
def test_valores_invalidos_se_rechazan(flask_app, make_user, cambios):
    with flask_app.app_context():
        admin = _actor(make_user, "Administrador")
        with pytest.raises(AjustesError):
            actualizar_ajustes(admin, **cambios)
        assert OperationHistory.query.count() == 0


def test_un_valor_invalido_cancela_todo(flask_app, make_user):
    """Si un cambio es inválido, ninguno de los otros se aplica."""
    with flask_app.app_context():
        admin = _actor(make_user, "Administrador")
        with pytest.raises(AjustesError):
            actualizar_ajustes(admin, items_por_pagina=50,
                               sitio_en_mantenimiento="x")
        assert obtener_ajustes(
        ).items_por_pagina == DEFAULTS["items_por_pagina"]
