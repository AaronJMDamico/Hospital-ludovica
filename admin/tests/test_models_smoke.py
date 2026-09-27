from flask import Flask
from app.database.extensions import db
from app.database import models  # noqa: F401  (fuerza a registrar todos los modelos)

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
db.init_app(app)

with app.app_context():
    db.create_all()
    print("✅ Modelos OK, tablas creadas sin errores")
