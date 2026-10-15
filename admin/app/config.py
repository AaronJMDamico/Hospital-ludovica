"""Configuración de la aplicación Flask.

Los valores sensibles se leen de variables de entorno (o del archivo
``.env``, que Flask carga solo si ``python-dotenv`` está instalado).
"""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv, dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("URL")

def _env_bool(name, default=False):
    """Lee una variable de entorno booleana (1/true/yes/si)."""
    value = os.environ.get(name, str(default))
    return value.strip().lower() in {"1", "true", "yes", "si"}


def obtener_secret_key_produccion():
    """Lee la clave de entorno o del archivo materializado por Vault Agent."""
    clave = os.environ.get("SECRET_KEY")
    if clave:
        return clave

    archivo = os.environ.get("SECRET_KEY_FILE")
    if archivo:
        try:
            clave = Path(archivo).read_text(encoding="utf-8").strip()
        except OSError as error:
            raise RuntimeError(
                f"No se pudo leer SECRET_KEY_FILE ({archivo!r})."
            ) from error
        if clave:
            return clave

    return None


class Config:
    """Configuración base de la aplicación privada de administración."""

    DEBUG = False
    values = dotenv_values('.env')
    SECRET_KEY = values.get("SECRET_KEY") or 'PRODUCTION_SECRET'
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


class DevelopmentConfig(Config):
    """Configuración local: debug habilitado y cookies sin requisito HTTPS."""

    DEBUG = True
    SESSION_COOKIE_SECURE = False


class ProductionConfig(Config):
    """Configuración de despliegue: secretos externos y cookies HTTPS."""

    SECRET_KEY = obtener_secret_key_produccion()
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", True)


config = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
}
