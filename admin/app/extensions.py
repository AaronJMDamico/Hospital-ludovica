"""Instancias compartidas de las extensiones de Flask.

Se definen acá, separadas de la application factory, para evitar
importaciones circulares entre app/__init__.py y app/models/.
"""
from flask import Migrate, Session, SQLAlchemy

db = SQLAlchemy()
migrate = Migrate()
session = Session()
