"""Servicio de consulta de cupos por sector y tipo de comida."""
from app.services.quotas import cantidad_de_cupo, cupos_de_sector, obtener_cupo
from tests.api_helpers import crear_sector
from tests.cupos_helpers import cambiar_cantidad_cupo, comida_id, crear_cupo

ID_INEXISTENTE = 999999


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