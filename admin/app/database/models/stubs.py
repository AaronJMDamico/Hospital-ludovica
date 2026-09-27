from app.database.extensions import db


class Usuario(db.Model):
    __tablename__ = "usuario"
    id = db.Column(db.Integer, primary_key=True)


class Sector(db.Model):
    __tablename__ = "sector"
    id = db.Column(db.Integer, primary_key=True)


class Personal(db.Model):
    __tablename__ = "personal"
    id = db.Column(db.Integer, primary_key=True)


class TipoMenu(db.Model):
    __tablename__ = "tipo_menu"
    id = db.Column(db.Integer, primary_key=True)
    # General, Vegetariano, Celiaco
    nombre = db.Column(db.String(30), unique=True, nullable=False)
