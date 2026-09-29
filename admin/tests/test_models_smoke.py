"""Smoke test: valida que todos los modelos definidos en app/database/models
puedan crear sus tablas sin errores (sintaxis, relaciones, FKs)."""

from flask import Flask
from app.extensions import db
import app.database.models  # noqa: F401  (registra todos los modelos)


def test_create_all():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    db.init_app(app)

    with app.app_context():
        db.create_all()
        print("Modelos OK, tablas creadas sin errores")


if __name__ == "__main__":
    test_create_all()
