from dataclasses import dataclass

from flask import render_template


@dataclass
class HTTPError:
    code: int
    message: str
    description: str

def not_found(e):
    error = HTTPError(404, "Página no encontrada",
                  "Esa página no existe. Intenta revisar el URL")
    return render_template('error.html', error=error), 404

def not_auth(e):
    error = HTTPError(401, "Acceso no autorizado",
                  "No tienes acceso para entrar a esta página")
    return render_template('error.html', error=error), 401

def internal(e):
    error = HTTPError(500, "Error interno del servidor",
                  "Lo lamentamos. Ocurrió un error en nuestro servidor.")
    return render_template('error.html', error=error), 500