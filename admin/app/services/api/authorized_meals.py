"""Consulta de comidas autorizadas y su estado de entrega."""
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
    return Staff.find_by_id(persona_id)
