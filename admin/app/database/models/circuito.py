from datetime import datetime
from app.database.extensions import db


class Cupo(db.Model):
    __tablename__ = "cupo"
    id = db.Column(db.Integer, primary_key=True)
    cantidad = db.Column(db.Integer, nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_modificacion = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    sector_id = db.Column(db.Integer, db.ForeignKey(
        "sector.id"), nullable=False)
    tipo_comida_id = db.Column(db.Integer, db.ForeignKey(
        "tipo_comida.id"), nullable=False)

    __table_args__ = (
        db.UniqueConstraint("sector_id", "tipo_comida_id",
                            name="uq_cupo_sector_comida"),
        db.CheckConstraint("cantidad > 0", name="ck_cupo_cantidad_positiva"),
    )


class Pedido(db.Model):
    __tablename__ = "pedido"
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False, index=True)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_modificacion = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    sector_id = db.Column(db.Integer, db.ForeignKey(
        "sector.id"), nullable=False)
    estado_pedido_id = db.Column(db.Integer, db.ForeignKey(
        "estado_pedido.id"), nullable=False, index=True)
    creado_por_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    modificado_por_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), nullable=True)

    detalles = db.relationship(
        "PedidoDetalle", backref="pedido", cascade="all, delete-orphan")

    __table_args__ = (
        db.UniqueConstraint("sector_id", "fecha",
                            name="uq_pedido_sector_fecha"),
    )


class PedidoDetalle(db.Model):
    __tablename__ = "pedido_detalle"
    id = db.Column(db.Integer, primary_key=True)

    pedido_id = db.Column(db.Integer, db.ForeignKey(
        "pedido.id", ondelete="CASCADE"), nullable=False)
    tipo_comida_id = db.Column(db.Integer, db.ForeignKey(
        "tipo_comida.id"), nullable=False)
    persona_id = db.Column(db.Integer, db.ForeignKey(
        "personal.id"), nullable=False)
    tipo_menu_id = db.Column(db.Integer, db.ForeignKey(
        "tipo_menu.id"), nullable=False)
    condicion_id = db.Column(db.Integer, db.ForeignKey(
        "condicion_solicitud.id"), nullable=False)

    __table_args__ = (
        db.UniqueConstraint("pedido_id", "tipo_comida_id",
                            "persona_id", name="uq_pedido_detalle_persona_comida"),
    )


class Autorizacion(db.Model):
    __tablename__ = "autorizacion"
    id = db.Column(db.Integer, primary_key=True)
    fecha_hora = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    motivo_rechazo = db.Column(db.String(255), nullable=True)

    pedido_id = db.Column(db.Integer, db.ForeignKey(
        "pedido.id"), nullable=False, unique=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey(
        "usuario.id"), nullable=False)

    detalles = db.relationship(
        "AutorizacionDetalle", backref="autorizacion", cascade="all, delete-orphan")


class AutorizacionDetalle(db.Model):
    __tablename__ = "autorizacion_detalle"
    id = db.Column(db.Integer, primary_key=True)
    autorizada = db.Column(db.Boolean, nullable=False)

    autorizacion_id = db.Column(db.Integer, db.ForeignKey(
        "autorizacion.id"), nullable=False)
    pedido_detalle_id = db.Column(db.Integer, db.ForeignKey(
        "pedido_detalle.id"), nullable=False, unique=True)


class Entrega(db.Model):
    __tablename__ = "entrega"
    id = db.Column(db.Integer, primary_key=True)
    fecha_hora = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    usuario_id = db.Column(db.Integer, db.ForeignKey(
        "usuario.id"), nullable=False)
    responsable_id = db.Column(
        db.Integer, db.ForeignKey("personal.id"), nullable=False)

    detalles = db.relationship(
        "EntregaDetalle", backref="entrega", cascade="all, delete-orphan")


class EntregaDetalle(db.Model):
    __tablename__ = "entrega_detalle"
    id = db.Column(db.Integer, primary_key=True)

    entrega_id = db.Column(db.Integer, db.ForeignKey(
        "entrega.id"), nullable=False)
    autorizacion_detalle_id = db.Column(db.Integer, db.ForeignKey(
        "autorizacion_detalle.id"), nullable=False, unique=True)
    tipo_menu_id = db.Column(db.Integer, db.ForeignKey(
        "tipo_menu.id"), nullable=False)
