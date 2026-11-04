"""Decoradores de autorización por permisos para vistas web."""

from functools import wraps
from flask import abort, g

# ----------------------------------------------------------------------
# Permiso sin restricción de rol
# ----------------------------------------------------------------------

def permission_required(nombre: str):
    """Exige que el usuario autenticado posea el permiso indicado.
    Args:
        nombre: Código del permiso requerido.
    Returns:
        Decorador que aborta con 401 si no hay sesión o con 403 si el
        usuario no posee el permiso.
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            user = getattr(g, "current_user", None)
            if user is None:
                abort(401)
            if not user.has_permission(nombre):
                abort(403)
            return f(*args, **kwargs)
        return wrapped
    return decorator

# ----------------------------------------------------------------------
# Administrador
# ----------------------------------------------------------------------

def admin_permission_required(nombre: str):
    """Exige que el usuario autenticado posea el permiso de administración indicado.
    Args:
        nombre: Código del permiso requerido.
    Returns:
        Decorador que aborta con 401 si no hay sesión o con 403 si el
        usuario no posee el permiso.
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            user = getattr(g, "current_user", None)
            if user is None:
                abort(401)
            if not user.has_permission(nombre):
                abort(403)
            return f(*args, **kwargs)
        return wrapped
    return decorator

# ----------------------------------------------------------------------
# Jefe de Servicio
# ----------------------------------------------------------------------

def jefe_permission_required(nombre: str):
    """Exige el permiso indicado y que el usuario tenga un sector asignado.
    Args:
        nombre: Código del permiso requerido.
    Returns:
        Decorador que aborta con 401 si no hay sesión o con 403 si el
        usuario no tiene el permiso o carece de sector asignado.
    """
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            user = getattr(g, "current_user", None)
            if user is None:
                abort(401)
            if not user.has_permission(nombre):
                abort(403)
            if user.sector_id is None:
                abort(
                    403,
                    description=(
                        "No tenés un sector asignado. Solicitalo al "
                        "Administrador para poder operar con pedidos."
                    ),
                )
            return f(*args, **kwargs)
        return wrapped
    return decorator