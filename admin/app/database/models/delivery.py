"""Modelos de entregas de comidas y su detalle nominado."""
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import selectinload
from app.extensions import db


class Delivery(db.Model):
    """Operación de entrega de una o varias comidas por el Sector Comedor.

    Registra quién la realizó (``usuario``), cuándo (``fecha_hora``) y el
    miembro del personal que retiró las comidas (``responsable``). El detalle
    de cada comida entregada se guarda en ``DeliveryDetail``.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "entrega"

    id = db.Column(db.Integer, primary_key=True)
    fecha_hora = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    responsable_id = db.Column(db.Integer, db.ForeignKey("personal.id"), nullable=True)
    responsable_dni = db.Column(db.String(10), nullable=True)
    responsable_nombre = db.Column(db.String(80), nullable=True)
    responsable_apellido = db.Column(db.String(80), nullable=True)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    usuario = db.relationship("User", back_populates="entregas")
    responsable = db.relationship("Staff", back_populates="entregas_retiradas")

    detalles = db.relationship(
        "DeliveryDetail", back_populates="entrega", cascade="all, delete-orphan"
    )

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible de la entrega para depuración."""
        return f"<Entrega id={self.id} responsable_id={self.responsable_id}>"

    # ------------------------------------------------------------------
    # Persistencia
    # ------------------------------------------------------------------

    @classmethod
    def crear_con_detalles(cls, usuario_id: int, responsable_id: int | None,
                           autorizacion_detalles, responsable_tercero=None,
                           confirmar=True) -> "Delivery":
        """Crea la entrega con todos sus detalles en una única transacción.

        Args:
            usuario_id: Usuario autenticado que registra la entrega.
            responsable_id: Personal registrado que retira la comida, si aplica.
            autorizacion_detalles: Detalles autorizados que se entregan.
            responsable_tercero: Datos del responsable no registrado, si aplica.
            confirmar: Indica si el modelo debe confirmar la transacción.

        Returns:
            La entrega persistida.
        """
        try:
            entrega = cls(usuario_id=usuario_id, responsable_id=responsable_id)
            if responsable_tercero:
                entrega.responsable_dni = responsable_tercero["dni"]
                entrega.responsable_nombre = responsable_tercero["nombre"]
                entrega.responsable_apellido = responsable_tercero["apellido"]
            db.session.add(entrega)
            db.session.flush()
            for detalle in autorizacion_detalles:
                db.session.add(DeliveryDetail(
                    entrega_id=entrega.id,
                    autorizacion_detalle_id=detalle.id,
                    tipo_menu_id=detalle.pedido_detalle.tipo_menu_id,
                ))
            if confirmar:
                db.session.commit()
            return entrega
        except Exception:
            db.session.rollback()
            raise

    # ------------------------------------------------------------------
    # Búsquedas y listados
    # ------------------------------------------------------------------

    @classmethod
    def find_by_id(cls, delivery_id: int) -> "Delivery | None":
        """Devuelve la entrega por ID o None si no existe."""
        return db.session.get(cls, delivery_id)

    @classmethod
    def consulta_filtrada(cls, filtros: dict):
        """Construye el select de entregas con relaciones cargadas y filtros."""
        from app.database.models.authorization import AuthorizationDetail
        from app.database.models.request import Request, RequestDetail

        stmt = (
            db.select(cls)
            .options(
                selectinload(cls.usuario),
                selectinload(cls.responsable),
                selectinload(cls.detalles).options(
                    selectinload(DeliveryDetail.tipo_menu),
                    selectinload(DeliveryDetail.autorizacion_detalle)
                    .selectinload(AuthorizationDetail.pedido_detalle)
                    .options(
                        selectinload(RequestDetail.persona),
                        selectinload(RequestDetail.tipo_comida),
                    ),
                ),
            )
            .order_by(cls.fecha_hora.desc(), cls.id.desc())
        )
        if "fecha" in filtros:
            inicio = datetime.combine(filtros["fecha"], datetime.min.time())
            stmt = stmt.where(cls.fecha_hora >= inicio,
                              cls.fecha_hora < inicio + timedelta(days=1))
        if "sector_id" in filtros or "tipo_comida_id" in filtros:
            comidas = (
                db.select(DeliveryDetail.id)
                .join(AuthorizationDetail,
                      DeliveryDetail.autorizacion_detalle_id == AuthorizationDetail.id)
                .join(RequestDetail,
                      AuthorizationDetail.pedido_detalle_id == RequestDetail.id)
                .join(Request, RequestDetail.pedido_id == Request.id)
                .where(DeliveryDetail.entrega_id == cls.id)
            )
            if "sector_id" in filtros:
                comidas = comidas.where(Request.sector_id == filtros["sector_id"])
            if "tipo_comida_id" in filtros:
                comidas = comidas.where(
                    RequestDetail.tipo_comida_id == filtros["tipo_comida_id"])
            stmt = stmt.where(comidas.exists())
        return stmt


class DeliveryDetail(db.Model):
    """Comida puntual entregada dentro de una operación de entrega.

    Cada detalle se vincula con un único ``AuthorizationDetail`` (restricción
    ``unique``), de modo que una comida autorizada no pueda entregarse más de
    una vez.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "entrega_detalle"

    id = db.Column(db.Integer, primary_key=True)
    entrega_id = db.Column(db.Integer, db.ForeignKey(
        "entrega.id"), nullable=False)
    autorizacion_detalle_id = db.Column(
        db.Integer,
        db.ForeignKey("autorizacion_detalle.id"),
        unique=True,
        nullable=False,
    )
    tipo_menu_id = db.Column(db.Integer, db.ForeignKey(
        "tipo_menu.id"), nullable=False)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    entrega = db.relationship("Delivery", back_populates="detalles")
    autorizacion_detalle = db.relationship(
        "AuthorizationDetail", back_populates="entrega_detalle"
    )
    tipo_menu = db.relationship("MenuType", back_populates="entrega_detalles")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del detalle de entrega para depuración."""
        return f"<EntregaDetalle entrega_id={self.entrega_id}>"
