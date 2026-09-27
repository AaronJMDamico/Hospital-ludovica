from app.database.extensions import db


class TipoComida(db.Model):
    __tablename__ = "tipo_comida"
    id = db.Column(db.Integer, primary_key=True)
    # Desayuno, Almuerzo, Merienda, Cena
    nombre = db.Column(db.String(20), unique=True, nullable=False)


class EstadoPedido(db.Model):
    __tablename__ = "estado_pedido"
    id = db.Column(db.Integer, primary_key=True)
    # Confirmado, Autorizado, Rechazado
    nombre = db.Column(db.String(20), unique=True, nullable=False)


class CondicionSolicitud(db.Model):
    __tablename__ = "condicion_solicitud"
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(20), unique=True,
                       nullable=False)  # Regular, Excepcion
