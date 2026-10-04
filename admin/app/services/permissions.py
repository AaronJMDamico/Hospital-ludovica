"""Decoradores de autenticación y autorización basados en la sesión.

Nota: si el módulo de login (sección 4 de la consigna) ya define
utilidades equivalentes, reemplazar los imports del controlador por esas
y descartar este archivo. Se asume que al iniciar sesión se guarda el id
del usuario en ``session["user_id"]`` y que existe un endpoint
``auth.login``.
"""
import logging
from functools import wraps

from flask import abort, flash, g, redirect, session, url_for

from app.database.models.permission import Permission
from app.database.models.role import RolePermission
from app.database.models.user import User
from app.extensions import db

logger = logging.getLogger(__name__)

SESSION_USER_KEY = "user_id"
LOGIN_ENDPOINT = "auth.login"


def get_current_user():
    """Devuelve el usuario activo de la sesión, o ``None`` si no hay."""
    user_id = session.get(SESSION_USER_KEY)
    if user_id is None:
        return None
    user = db.session.get(User, user_id)
    if user is None or not user.activo:
        return None
    return user


def user_has_permission(user, permission_name):
    """Indica si el rol del usuario tiene asignado el permiso dado."""
    found = (
        db.session.query(RolePermission.id)
        .join(Permission, Permission.id == RolePermission.permiso_id)
        .filter(
            RolePermission.rol_id == user.rol_id,
            Permission.nombre == permission_name,
        )
        .first()
    )
    return found is not None


def permission_required(permission_name):
    """Exige sesión iniciada y el permiso indicado (patrón ``modulo_accion``).

    Sin sesión redirige al login; con sesión pero sin permiso responde 403.
    Deja el usuario autenticado disponible en ``flask.g.current_user``.
    """

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if user is None:
                flash("Iniciá sesión para continuar.", "warning")
                return redirect(url_for(LOGIN_ENDPOINT))
            if not user_has_permission(user, permission_name):
                logger.warning(
                    "Acceso denegado: usuario_id=%s permiso=%s", user.id, permission_name
                )
                abort(403)
            g.current_user = user
            return view(*args, **kwargs)

        return wrapped

    return decorator
