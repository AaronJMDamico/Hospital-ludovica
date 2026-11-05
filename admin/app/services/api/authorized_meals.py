"""Consulta y exportación de comidas autorizadas y su estado de entrega."""
import csv
import io

from app.database.models import AuthorizationDetail, Staff
from app.extensions import db
from app.utils.paginations import paginate


def buscar_comidas_autorizadas(filtros):
    """Devuelve una página de comidas autorizadas según los filtros."""
    return paginate(AuthorizationDetail.comidas_autorizadas(filtros))


def comidas_de_persona(persona_id, fecha):
    """Todas las comidas autorizadas de una persona en una fecha."""
    return AuthorizationDetail.de_persona(persona_id, fecha)


def obtener_persona(persona_id):
    """Devuelve la persona con ese id, o None si no existe."""
    return Staff.obtener(persona_id)


def exportar_comidas_autorizadas_csv(filtros) -> str:
    """Genera el CSV de comidas autorizadas para los filtros recibidos.

    Args:
        filtros: Filtros validados para la consulta de comidas autorizadas.

    Returns:
        Contenido CSV con una fila por persona y comida autorizada.
    """
    salida = io.StringIO(newline="")
    writer = csv.writer(salida)
    writer.writerow([
        "apellido y nombre", "DNI", "sector", "desayuno",
        "almuerzo", "merienda", "cena", "tipo de menú",
    ])
    consulta = AuthorizationDetail.comidas_autorizadas(filtros)
    for detalle in db.session.scalars(consulta):
        persona = detalle.pedido_detalle.persona
        comida = detalle.pedido_detalle.tipo_comida.nombre.lower()
        writer.writerow([
            f"{persona.apellido}, {persona.nombre}",
            persona.dni,
            detalle.pedido_detalle.pedido.sector.nombre,
            "Sí" if comida == "desayuno" else "",
            "Sí" if comida == "almuerzo" else "",
            "Sí" if comida == "merienda" else "",
            "Sí" if comida == "cena" else "",
            detalle.pedido_detalle.tipo_menu.nombre,
        ])
    return salida.getvalue()
