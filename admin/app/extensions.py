"""Instancias compartidas de las extensiones de Flask.

Se definen acá, separadas de la application factory, para evitar
importaciones circulares entre app/__init__.py y app/models/.
"""
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_wtf import CSRFProtect
from flask_session import Session

db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()
session = Session()
