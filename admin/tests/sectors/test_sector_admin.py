"""Reglas de negocio para la administración de sectores."""
import pytest

from app.database.models import Role, Sector, User
from app.extensions import db
from app.services.sectors.management import (
    SectorError,
    obtener_sector_activo,
    validar_datos,
    validar_eliminable,
    validar_jefes,
)


def test_validar_datos_normaliza_campos(flask_app):
    with flask_app.app_context():
        assert validar_datos("  Pediatría  ", "  Guardia  ") == {
            "nombre": "Pediatría",
            "descripcion": "Guardia",
            "activo": True,
        }


@pytest.mark.parametrize(
    ("nombre", "descripcion", "activo"),
    [
        (" ", None, True),
        ("x" * 121, None, True),
        ("Nuevo", "x" * 256, True),
        ("Nuevo", None, "false"),
    ],
)
def test_validar_datos_rechaza_campos_invalidos(
    flask_app, nombre, descripcion, activo
):
    with flask_app.app_context(), pytest.raises(SectorError):
        validar_datos(nombre, descripcion, activo)


def test_validar_datos_rechaza_nombre_duplicado_sin_distinguir_mayusculas(
    flask_app,
):
    with flask_app.app_context():
        db.session.add(Sector(nombre="Terapia Intensiva"))
        db.session.commit()

        with pytest.raises(SectorError, match="Ya existe"):
            validar_datos(" terapia intensiva ")


def test_validar_datos_permite_editar_sin_cambiar_nombre(flask_app):
    with flask_app.app_context():
        sector = Sector(nombre="Terapia Intensiva")
        db.session.add(sector)
        db.session.commit()

        assert (
            validar_datos(sector.nombre, sector_id=sector.id)["nombre"]
            == sector.nombre
        )


def test_validar_jefes_requiere_existencia_y_rol_correcto(flask_app, make_user):
    jefe_id = make_user("Jefe de Servicio")
    otro_usuario_id = make_user("Sector Comedor")

    with flask_app.app_context():
        with pytest.raises(SectorError, match="no existen"):
            validar_jefes([999999])
        with pytest.raises(SectorError, match="Jefe de Servicio"):
            validar_jefes([otro_usuario_id])
        assert validar_jefes([jefe_id])[0].id == jefe_id


def test_validar_jefes_impide_asignacion_a_dos_sectores(flask_app, make_user):
    with flask_app.app_context():
        sector = Sector(nombre="Sector existente")
        db.session.add(sector)
        db.session.commit()
        jefe_id = make_user("Jefe de Servicio", sector_id=sector.id)
        otro_sector = Sector(nombre="Otro sector")
        db.session.add(otro_sector)
        db.session.commit()

        with pytest.raises(SectorError, match="otro sector"):
            validar_jefes([jefe_id], otro_sector.id)


def test_sector_inactivo_no_admite_nuevas_asignaciones(flask_app, make_user):
    jefe_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        sector = Sector(nombre="Sector inactivo", activo=False)
        db.session.add(sector)
        db.session.commit()

        with pytest.raises(SectorError, match="inactivo"):
            validar_jefes([jefe_id], sector.id)
        with pytest.raises(SectorError, match="inactivo"):
            obtener_sector_activo(sector.id)


def test_sector_inactivo_conserva_asignacion_existente(flask_app, make_user):
    with flask_app.app_context():
        sector = Sector(nombre="Sector histórico", activo=False)
        db.session.add(sector)
        db.session.commit()
        jefe_id = make_user("Jefe de Servicio", sector_id=sector.id)

        assert validar_jefes([jefe_id], sector.id)[0].sector_id == sector.id


def test_validar_eliminable_bloquea_sectores_con_usuarios(flask_app, make_user):
    jefe_id = make_user("Jefe de Servicio")
    with flask_app.app_context():
        sector = Sector(nombre="Sector con jefe")
        db.session.add(sector)
        db.session.commit()
        db.session.get(User, jefe_id).sector_id = sector.id
        db.session.commit()

        with pytest.raises(SectorError, match="desactivarse"):
            validar_eliminable(sector)


def test_permisos_de_sectores_segun_rol(flask_app):
    with flask_app.app_context():
        jefe = Role.query.filter_by(nombre="Jefe de Servicio").one()
        permisos_jefe = {
            asignacion.permiso.nombre for asignacion in jefe.permisos
        }
        assert "sector_index" not in permisos_jefe
        assert "sector_show" not in permisos_jefe

        for nombre_rol in ("Servicio de Alimentacion", "Sector Comedor"):
            rol = Role.query.filter_by(nombre=nombre_rol).one()
            permisos = {asignacion.permiso.nombre for asignacion in rol.permisos}
            assert {"sector_index", "sector_show"} <= permisos

        admin = Role.query.filter_by(nombre="Administrador").one()
        permisos_admin = {
            asignacion.permiso.nombre for asignacion in admin.permisos
        }
        assert {
            "sector_index",
            "sector_show",
            "sector_new",
            "sector_update",
            "sector_destroy",
        } <= permisos_admin


def test_validar_eliminable_permite_sector_sin_registros(flask_app):
    with flask_app.app_context():
        sector = Sector(nombre="Sector vacío")
        db.session.add(sector)
        db.session.commit()

        validar_eliminable(sector)
