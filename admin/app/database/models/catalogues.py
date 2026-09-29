"""Tablas de catálogo: valores predefinidos usados en todo el sistema."""
from app.extensions import db


class StaffType(db.Model):
    """Tipo de personal: Residente o Personal Fijo."""

    __tablename__ = "tipo_personal"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)
    requiere_sector = db.Column(db.Boolean, nullable=False, default=True)

    personal = db.relationship("Staff", back_populates="tipo_personal")

    def __repr__(self):
        return f"<TipoPersonal {self.nombre}>"


class MenuType(db.Model):
    """Tipo de menú: General, Vegetariano o Celíaco."""

    __tablename__ = "tipo_menu"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    personal = db.relationship("Staff", back_populates="tipo_menu")
    pedido_detalles = db.relationship(
        "RequestDetail", back_populates="tipo_menu")
    entrega_detalles = db.relationship(
        "DeliveryDetail", back_populates="tipo_menu")

    def __repr__(self):
        return f"<TipoMenu {self.nombre}>"


class FoodType(db.Model):
    """Tipo de comida: Desayuno, Almuerzo, Merienda o Cena."""

    __tablename__ = "tipo_comida"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    cupos = db.relationship("Quota", back_populates="tipo_comida")
    pedido_detalles = db.relationship(
        "RequestDetail", back_populates="tipo_comida")

    def __repr__(self):
        return f"<TipoComida {self.nombre}>"


class RequestState(db.Model):
    """Estado de un pedido: Confirmado, Autorizado o Rechazado."""

    __tablename__ = "estado_pedido"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    pedidos = db.relationship("Request", back_populates="estado_pedido")

    def __repr__(self):
        return f"<EstadoPedido {self.nombre}>"


class RequestCondition(db.Model):
    """Condición de una solicitud dentro de un pedido: Regular o Excepción."""

    __tablename__ = "condicion_solicitud"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    pedido_detalles = db.relationship(
        "RequestDetail", back_populates="condicion")

    def __repr__(self):
        return f"<CondicionSolicitud {self.nombre}>"
