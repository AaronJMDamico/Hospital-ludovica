"""Consulta y exportación de comidas autorizadas y su estado de entrega."""
import csv
import io

from app.database.models import AuthorizationDetail, Staff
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
    personas = {}
    for detalle in AuthorizationDetail.listar_comidas_autorizadas(filtros):
        persona = detalle.pedido_detalle.persona
        comida = detalle.pedido_detalle.tipo_comida.nombre.lower()
        pedido = detalle.pedido_detalle.pedido
        clave = (persona.id, pedido.fecha, pedido.sector_id)
        fila = personas.setdefault(clave, {
            "nombre": f"{persona.apellido}, {persona.nombre}",
            "dni": persona.dni,
            "sector": pedido.sector.nombre,
            "comidas": set(),
            "menus": set(),
        })
        fila["comidas"].add(comida)
        fila["menus"].add(detalle.pedido_detalle.tipo_menu.nombre)
    for fila in personas.values():
        writer.writerow([
            fila["nombre"],
            fila["dni"],
            fila["sector"],
            "Sí" if "desayuno" in fila["comidas"] else "",
            "Sí" if "almuerzo" in fila["comidas"] else "",
            "Sí" if "merienda" in fila["comidas"] else "",
            "Sí" if "cena" in fila["comidas"] else "",
            ", ".join(sorted(fila["menus"])),
        ])
    return salida.getvalue()
