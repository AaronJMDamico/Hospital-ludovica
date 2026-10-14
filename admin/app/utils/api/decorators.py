"""Autenticación, permisos y alcance por sector para las vistas de la API."""
from functools import wraps

from flask import abort, current_app, g, request

from app.services.api.api_token import extraer_token_bearer, obtener_token_valido
from app.services.users.management import ROL_JEFE
from app.utils.api.errors import api_error

ROLES_API = (
    "Jefe de Servicio",
    "Servicio de Alimentacion",
    "Sector Comedor",
    "Administrador",
)

MENSAJE_SIN_AUTORIZACION = "Token de acceso inválido o ausente."
MENSAJE_ROL = "Tu rol no tiene acceso a la API."
MENSAJE_PERMISO = "No tenés permiso para realizar esta acción."


def _autenticar_request():
    """Valida el Bearer del request y devuelve ``(registro, error)``.

    Si el token es válido y el rol sigue permitido, ``error`` es None;
    si no, ``registro`` es None y ``error`` es la respuesta 401 (mismo
    mensaje único, sin revelar el motivo) o 403 de rol.
    """
    token = extraer_token_bearer(request.headers.get("Authorization"))
    registro = obtener_token_valido(token)
    if registro is None:
        return None, api_error(401, MENSAJE_SIN_AUTORIZACION)
    if registro.usuario.rol.nombre not in ROLES_API:
        return None, api_error(403, MENSAJE_ROL)
    return registro, None


def token_required(view):
    """Exige un token Bearer válido y expone el usuario en ``g``.

    Deja en ``g.current_user`` el User del token y en ``g.api_token``
    el AccessToken. Nunca lee el body ni usa la sesión web.
    """

    @wraps(view)
    def wrapper(*args, **kwargs):
        registro, error = _autenticar_request()
        if error is not None:
            return error
        g.current_user = registro.usuario
        g.api_token = registro
        return view(*args, **kwargs)

    return wrapper


def api_permission_required(permiso):
    """Exige el permiso indicado, autenticando si hace falta.

    Funciona sola o apilada debajo de ``token_required``: si ``g`` ya
    trae el token y el usuario, no vuelve a consultar la base.
    """

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if (
                g.get("api_token") is not None
                and g.get("current_user") is not None
            ):
                registro = g.api_token
            else:
                registro, error = _autenticar_request()
                if error is not None:
                    return error
                g.current_user = registro.usuario
                g.api_token = registro
            if not g.current_user.has_permission(permiso):
                current_app.logger.warning(
                    "Acceso a la API denegado (usuario_id=%s, permiso=%s).",
                    g.current_user.id,
                    permiso,
                )
                return api_error(403, MENSAJE_PERMISO)
            return view(*args, **kwargs)

        return wrapper

    return decorator


def sector_del_jefe():
    """Devuelve el alcance por sector del usuario autenticado.

    Es el sector del token (``g.current_user``), nunca un parámetro del
    cliente: aunque el request traiga otro sector, se ignora. Devuelve
    el ``sector_id`` si es Jefe de Servicio y None para el resto.

    Un Jefe de Servicio sin sector asignado corta con 403: devolver
    None sería ambiguo y una vista que filtra solo cuando hay sector
    le mostraría todo. Sin usuario autenticado en ``g`` levanta
    RuntimeError, porque es un error de programación (vista sin
    proteger). Ejemplo de uso::

        @api_bp.get("/requests")
        @token_required
        @api_permission_required("pedido_index")
        def listar():
            sector_id = sector_del_jefe()  # None si no es Jefe de Servicio
            ...
    """
    usuario = g.get("current_user")
    if usuario is None:
        raise RuntimeError(
            "sector_del_jefe requiere una vista protegida con token."
        )
    if usuario.rol.nombre != ROL_JEFE:
        return None
    if usuario.sector_id is None:
        abort(403)
    return usuario.sector_id
