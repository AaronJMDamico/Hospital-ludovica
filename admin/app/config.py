"""Configuración de la aplicación Flask.

Los valores sensibles se leen de variables de entorno (o del archivo
``.env``, que Flask carga solo si ``python-dotenv`` está instalado).
"""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv, dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent
ADMIN_DIR = BASE_DIR.parent
load_dotenv(ADMIN_DIR / ".env", override=True)
load_dotenv(BASE_DIR / ".env", override=True)
load_dotenv(override=True)
DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("URL")

# En el servidor de despliegue (donde Vault inyecta URL), asegura valores por
# defecto para CORS y Google OAuth si el archivo .env de app no fue cargado.
if os.environ.get("URL"):
    if not os.environ.get("API_CORS_ORIGINS"):
        os.environ["API_CORS_ORIGINS"] = "https://grupo17.proyecto2026.linti.unlp.edu.ar"
    if not os.environ.get("GOOGLE_CLIENT_ID"):
        os.environ["GOOGLE_CLIENT_ID"] = (
            "129708112823-jpm8ri4jrj45l3iaq9qehg3h98esdrqo.apps.googleusercontent.com"
        )


class Config:
    """Configuración base de la aplicación privada de administración."""

    DEBUG = False
    values = dotenv_values(ADMIN_DIR / ".env") or dotenv_values(".env")
    SECRET_KEY = os.environ.get("SECRET_KEY") or values.get("SECRET_KEY") or "PRODUCTION_SECRET"
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/alimentacion",
    )
    GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")

    # Sesiones del lado del servidor (Flask-Session).
    SESSION_TYPE = "filesystem"
    SESSION_FILE_DIR = str(BASE_DIR / "flask_session")
    SESSION_PERMANENT = True
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    # Evita errores por conexiones cerradas en el pool de PostgreSQL (p. ej. uWSGI).
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Cookie de sesión segura. SESSION_COOKIE_SECURE exige HTTPS: dejar en
    # False en desarrollo local y activarlo (=true) en el servidor.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


class DevelopmentConfig(Config):
    """Configuración local: debug habilitado y cookies sin requisito HTTPS."""

    DEBUG = True
    SESSION_COOKIE_SECURE = False


class ProductionConfig(Config):
    """Configuración de despliegue: secretos externos y cookies HTTPS."""

    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SESSION_COOKIE_SECURE = True


config = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
}
