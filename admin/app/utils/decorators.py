from functools import wraps
from flask import abort, g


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