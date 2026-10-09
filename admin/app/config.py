"""Configuración de la aplicación Flask.

Los valores sensibles se leen de variables de entorno (o del archivo
``.env``, que Flask carga solo si ``python-dotenv`` está instalado).
"""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

def _env_bool(name, default=False):
    """Lee una variable de entorno booleana (1/true/yes/si)."""
    value = os.environ.get(name, str(default))
    return value.strip().lower() in {"1", "true", "yes", "si"}


class Config:
    """Configuración base de la aplicación privada de administración."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/alimentacion",
    )

    # Sesiones del lado del servidor (Flask-Session).
    SESSION_TYPE = "filesystem"
    SESSION_FILE_DIR = str(BASE_DIR / "flask_session")
    SESSION_PERMANENT = True
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    # Cookie de sesión segura. SESSION_COOKIE_SECURE exige HTTPS: dejar en
    # False en desarrollo local y activarlo (=true) en el servidor.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)