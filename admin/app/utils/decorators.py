"""Decoradores de permiso para las vistas web.

Todos comparten el mismo orden de evaluación: 401 si no hay sesión
(``g.current_user`` nulo) y 403 si el usuario no cumple las condiciones de
acceso. Se aplican debajo del decorador de ruta del blueprint."""

from functools import wraps
from flask import abort, g

# ----------------------------------------------------------------------
# Permiso sin restricción de rol
# ----------------------------------------------------------------------

def permission_required(nombre):
    """Restringe una vista a los usuarios que tengan el permiso indicado."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = g.get("current_user")
            if user is None:
                abort(401)                      # sin sesión
            if not user.has_permission(nombre):
                abort(403)                      # logueado, pero sin permiso
            return view(*args, **kwargs)
        return wrapper
    return decorator

# ----------------------------------------------------------------------
# Administrador
# ----------------------------------------------------------------------

def admin_permission_required(nombre):
    """Restringe una vista al Administrador que tenga el permiso indicado."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = g.get("current_user")
            if user is None:
                abort(401)
            if user.rol.nombre != "Administrador" or not user.has_permission(nombre):
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator

# ----------------------------------------------------------------------
# Jefe de Servicio
# ----------------------------------------------------------------------

def jefe_permission_required(nombre):
    """Restringe una vista al Jefe de Servicio con el permiso y un sector asignado."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = g.get("current_user")
            if user is None:
                abort(401)
            if user.rol.nombre != "Jefe de Servicio" or not user.has_permission(nombre):
                abort(403)
            if user.sector_id is None:
                abort(
                    403,
                    description="Tu usuario no tiene un sector asignado. "
                                "Contactá al Administrador.",
                )
            return view(*args, **kwargs)
        return wrapper
    return decorator