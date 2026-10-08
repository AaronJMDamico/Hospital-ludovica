"""Lectura de los parámetros generales del sistema y modo mantenimiento."""
from flask import g, render_template, request

from app.database.models.configuration import Configuration

DEFAULT_ITEMS_POR_PAGINA = 25
# La consigna fija un máximo de 25 registros por página en los listados.
MAX_ITEMS_POR_PAGINA = 25

# Endpoints que siguen accesibles con el sitio en mantenimiento, para que
# un Administrador pueda iniciar sesión y desactivar el modo. Deben
# coincidir con los públicos de ``PUBLIC_ENDPOINTS`` en ``create_app``.
ENDPOINTS_EXENTOS = {"loginController.login", "loginController.logout", "static"}


def get_items_per_page():
    """Devuelve la cantidad de filas por página que deben usar los listados.

    Toma el valor de ``Configuration`` y lo acota entre 1 y el máximo de la
    consigna. Si el seed todavía no creó la fila, usa el valor por defecto.
    """
    config = Configuration.obtener()
    valor = config.items_por_pagina if config else DEFAULT_ITEMS_POR_PAGINA
    return max(1, min(valor, MAX_ITEMS_POR_PAGINA))


def register_maintenance(app):
    """Registra el control de modo mantenimiento antes de cada request.

    Debe llamarse DESPUÉS de definir el ``before_request`` de login, porque
    Flask los ejecuta en orden de registro y este usa ``g.current_user``.
    Con ``sitio_en_mantenimiento`` activo, todos los usuarios que no sean
    Administrador reciben un 503 con el mensaje configurado.
    """

    @app.before_request
    def check_maintenance():
        if request.endpoint is None or request.endpoint in ENDPOINTS_EXENTOS:
            return None
        config = Configuration.obtener()
        if config is None or not config.sitio_en_mantenimiento:
            return None
        user = g.get("current_user")
        if user is not None and user.rol.nombre == "Administrador":
            return None
        return render_template("maintenance.html", mensaje=config.mensaje_mantenimiento), 503
