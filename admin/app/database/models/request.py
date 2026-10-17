"""Modelos de pedidos de comida y su detalle nominado."""
from datetime import datetime

from app.extensions import db

"""Solicitud nominada de una comida para una persona dentro de un pedido."""
from sqlalchemy import Date, case, cast, func

# Agrupamientos válidos: viven junto a la consulta que los implementa
TEMPORALES = {"dia": "day", "semana": "week", "mes": "month"}
ENTIDADES = {"sector", "comida", "tipo_menu"}
AGRUPAMIENTOS = set(TEMPORALES) | ENTIDADES

class Request(db.Model):
    """Pedido de comidas de un sector para una fecha determinada."""

    __tablename__ = "pedido"
    __table_args__ = (
        db.UniqueConstraint("sector_id", "fecha",
                            name="uq_pedido_sector_fecha"),
    )

    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False, index=True)
    fecha_creacion = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=datetime.utcnow)

    sector_id = db.Column(db.Integer, db.ForeignKey(
        "sector.id"), nullable=False)
    estado_pedido_id = db.Column(
        db.Integer, db.ForeignKey("estado_pedido.id"), nullable=False, index=True
    )
    creado_por_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    modificado_por_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), nullable=True
    )

    sector = db.relationship("Sector", back_populates="pedidos")
    estado_pedido = db.relationship("RequestState", back_populates="pedidos")
    creado_por = db.relationship(
        "User", foreign_keys=[creado_por_id], back_populates="pedidos_creados"
    )
    modificado_por = db.relationship(
        "User",
        foreign_keys=[modificado_por_id],
        back_populates="pedidos_modificados",
    )

    detalles = db.relationship(
        "RequestDetail", back_populates="pedido", cascade="all, delete-orphan"
    )
    autorizacion = db.relationship(
        "Authorization", back_populates="pedido", uselist=False
    )

    def __repr__(self):
        return f"<Pedido sector_id={self.sector_id} fecha={self.fecha}>"


class RequestDetail(db.Model):


    __tablename__ = "pedido_detalle"
    __table_args__ = (
        db.UniqueConstraint(
            "pedido_id",
            "tipo_comida_id",
            "persona_id",
            name="uq_pedido_detalle_persona_comida",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    pedido_id = db.Column(
        db.Integer, db.ForeignKey("pedido.id", ondelete="CASCADE"), nullable=False
    )
    tipo_comida_id = db.Column(
        db.Integer, db.ForeignKey("tipo_comida.id"), nullable=False
    )
    persona_id = db.Column(db.Integer, db.ForeignKey(
        "personal.id"), nullable=False)
    tipo_menu_id = db.Column(db.Integer, db.ForeignKey(
        "tipo_menu.id"), nullable=False)
    condicion_id = db.Column(
        db.Integer, db.ForeignKey("condicion_solicitud.id"), nullable=False
    )

    pedido = db.relationship("Request", back_populates="detalles")
    tipo_comida = db.relationship("FoodType", back_populates="pedido_detalles")
    persona = db.relationship("Staff", back_populates="pedido_detalles")
    tipo_menu = db.relationship("MenuType", back_populates="pedido_detalles")
    condicion = db.relationship(
        "RequestCondition", back_populates="pedido_detalles")

    autorizacion_detalle = db.relationship(
        "AuthorizationDetail", back_populates="pedido_detalle", uselist=False
    )

    def __repr__(self):
        return (
            f"<PedidoDetalle pedido_id={self.pedido_id} "
            f"persona_id={self.persona_id}>"
        )

    @staticmethod
    def _dimension(nombre):
        """Columnas, orden, joins y extractor para un agrupamiento."""
        from app.database.models.catalogues import FoodType, MenuType
        from app.database.models.sector import Sector

        if nombre in TEMPORALES:
            periodo = cast(
                func.date_trunc(TEMPORALES[nombre], Request.fecha), Date
            ).label(nombre)
            # Devuelve un objeto date; serializarlo es tarea del servicio
            return [periodo], [periodo], [], lambda m: m[nombre]

        if nombre == "sector":
            tabla, id_col, nom_col = Sector, Sector.id, Sector.nombre
            union = Request.sector_id == Sector.id
        elif nombre == "comida":
            tabla, id_col, nom_col = FoodType, FoodType.id, FoodType.nombre
            union = RequestDetail.tipo_comida_id == FoodType.id
        else:  # tipo_menu
            tabla, id_col, nom_col = MenuType, MenuType.id, MenuType.nombre
            union = RequestDetail.tipo_menu_id == MenuType.id

        c_id = id_col.label(f"{nombre}_id")
        c_nom = nom_col.label(f"{nombre}_nombre")
        return (
            [c_id, c_nom], [c_nom, c_id], [(tabla, union)],
            lambda m: {"id": m[f"{nombre}_id"], "nombre": m[f"{nombre}_nombre"]},
        )

    @classmethod
    def resumen(cls, desde=None, hasta=None, sector_id=None,
                tipo_comida_id=None, tipo_menu_id=None, agrupar=()):
        """Conteos de comidas pedidas, autorizadas y entregadas, agrupados.

        Devuelve una lista de dicts: {"grupo", "pedidas", "autorizadas",
        "entregadas"}. Sin ``agrupar`` devuelve una sola fila de totales.
        """
        from app.database.models.authorization import AuthorizationDetail
        from app.database.models.delivery import DeliveryDetail

        pedidas = func.count(cls.id).label("pedidas")
        autorizadas = func.count(
            case((AuthorizationDetail.autorizada.is_(True), 1))
        ).label("autorizadas")
        entregadas = func.count(DeliveryDetail.id).label("entregadas")

        dimensiones = [(n, *cls._dimension(n)) for n in agrupar]
        columnas = [c for _, cols, _, _, _ in dimensiones for c in cols]
        orden = [o for _, _, ord_, _, _ in dimensiones for o in ord_]

        stmt = (
            db.select(*columnas, pedidas, autorizadas, entregadas)
            .select_from(cls)
            .join(Request, cls.pedido_id == Request.id)
            .outerjoin(AuthorizationDetail,
                       AuthorizationDetail.pedido_detalle_id == cls.id)
            .outerjoin(DeliveryDetail,
                       DeliveryDetail.autorizacion_detalle_id == AuthorizationDetail.id)
        )
        for _, _, _, joins, _ in dimensiones:
            for tabla, condicion in joins:
                stmt = stmt.join(tabla, condicion)

        if desde:
            stmt = stmt.where(Request.fecha >= desde)
        if hasta:
            stmt = stmt.where(Request.fecha <= hasta)
        if sector_id:
            stmt = stmt.where(Request.sector_id == sector_id)
        if tipo_comida_id:
            stmt = stmt.where(cls.tipo_comida_id == tipo_comida_id)
        if tipo_menu_id:
            stmt = stmt.where(cls.tipo_menu_id == tipo_menu_id)
        if columnas:
            stmt = stmt.group_by(*columnas).order_by(*orden)

        filas = []
        for fila in db.session.execute(stmt):
            m = fila._mapping
            filas.append({
                "grupo": {n: extraer(m) for n, _, _, _, extraer in dimensiones},
                "pedidas": m["pedidas"],
                "autorizadas": m["autorizadas"],
                "entregadas": m["entregadas"],
            })
        return filas