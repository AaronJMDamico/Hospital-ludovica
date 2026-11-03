"""Modelo de cupos de comensales por sector y tipo de comida."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app.extensions import db


class Quota(db.Model):
    """Cantidad máxima de solicitudes regulares para un sector y comida.

    Hay a lo sumo un cupo por combinación de sector y tipo de comida
    (restricción ``uq_cupo_sector_comida``) y su cantidad debe ser positiva
    (restricción ``ck_cupo_cantidad_positiva``).
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "cupo"

    __table_args__ = (
        db.UniqueConstraint(
            "sector_id", "tipo_comida_id", name="uq_cupo_sector_comida"
        ),
        db.CheckConstraint("cantidad > 0", name="ck_cupo_cantidad_positiva"),
    )

    id = db.Column(db.Integer, primary_key=True)
    cantidad = db.Column(db.Integer, nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=lambda: datetime.now(timezone.utc))

    sector_id = db.Column(db.Integer, db.ForeignKey("sector.id"), nullable=False)
    tipo_comida_id = db.Column(db.Integer, db.ForeignKey("tipo_comida.id"), nullable=False)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    sector = db.relationship("Sector", back_populates="cupos")
    tipo_comida = db.relationship("FoodType", back_populates="cupos")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del cupo para depuración."""
        return f"<Cupo sector_id={self.sector_id} tipo_comida_id={self.tipo_comida_id}>"

    # ------------------------------------------------------------------
    # Persistencia con auditoría
    # ------------------------------------------------------------------

    @classmethod
    def crear_con_auditoria(cls, actor_id: int, sector_id: int,
                            tipo_comida_id: int, cantidad: int) -> "Quota":
        """Crea un cupo, registra la operación en auditoría y confirma."""
        from app.database.models.history import OperationHistory

        try:
            cupo = cls(
                sector_id=sector_id,
                tipo_comida_id=tipo_comida_id,
                cantidad=cantidad,
            )
            db.session.add(cupo)
            db.session.flush()
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="cupo",
                entidad_id=cupo.id,
                accion="crear",
                detalle={
                    "sector_id": sector_id,
                    "tipo_comida_id": tipo_comida_id,
                    "cantidad": cantidad,
                },
            )
            db.session.commit()
            return cupo
        except Exception:
            db.session.rollback()
            raise

    def actualizar_con_auditoria(self, actor_id: int, sector_id: int,
                                 tipo_comida_id: int, cantidad: int) -> None:
        """Actualiza el cupo, registra la operación en auditoría y confirma."""
        from app.database.models.history import OperationHistory

        try:
            self.sector_id = sector_id
            self.tipo_comida_id = tipo_comida_id
            self.cantidad = cantidad
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="cupo",
                entidad_id=self.id,
                accion="actualizar",
                detalle={
                    "sector_id": sector_id,
                    "tipo_comida_id": tipo_comida_id,
                    "cantidad": cantidad,
                },
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    # ------------------------------------------------------------------
    # Búsquedas por clave (un solo cupo)
    # ------------------------------------------------------------------

    @classmethod
    def find_by_id(cls, quota_id):
        """Devuelve el cupo por id o None si no existe."""
        return db.session.get(cls, quota_id)

    @classmethod
    def por_sector_y_comida(cls, sector_id, tipo_comida_id):
        """Devuelve el cupo de esa combinación, o None si no hay."""
        return db.session.scalar(
            db.select(cls).where(
                cls.sector_id == sector_id,
                cls.tipo_comida_id == tipo_comida_id,
            )
        )

    # ------------------------------------------------------------------
    # Listados y consultas
    # ------------------------------------------------------------------

    @classmethod
    def cantidades_por_sector(cls, sector_id):
        """Devuelve los cupos del sector indexados por tipo de comida."""
        filas = db.session.execute(
            db.select(cls.tipo_comida_id, cls.cantidad).where(
                cls.sector_id == sector_id
            )
        ).all()
        return {tipo_comida_id: cantidad for tipo_comida_id, cantidad in filas}

    @classmethod
    def find_by_sector(cls, sector_id):
        """Cupos del sector ordenados por tipo de comida."""
        return db.session.scalars(
            db.select(cls)
            .where(cls.sector_id == sector_id)
            .options(selectinload(cls.tipo_comida))
            .order_by(cls.tipo_comida_id)
        ).all()

    @classmethod
    def consulta(cls, sector_id=None, tipo_comida_id=None):
        """Arma el select de cupos con filtros opcionales, ordenado para el listado."""
        from app.database.models.sector import Sector

        consulta = (
            db.select(cls)
            .join(Sector, cls.sector_id == Sector.id)
            .order_by(Sector.nombre, cls.tipo_comida_id)
        )
        if sector_id is not None:
            consulta = consulta.where(cls.sector_id == sector_id)
        if tipo_comida_id is not None:
            consulta = consulta.where(cls.tipo_comida_id == tipo_comida_id)
        return consulta

    @classmethod
    def consulta_vacia(cls):
        """Select que no devuelve filas (filtro sin coincidencias)."""
        return db.select(cls).where(False)

    # ------------------------------------------------------------------
    # Validaciones
    # ------------------------------------------------------------------

    @classmethod
    def existe_combinacion(cls, sector_id, tipo_comida_id, excluir_id=None) -> bool:
        """Indica si otro cupo ya usa esa combinación de sector y comida."""
        consulta = db.select(cls.id).where(
            cls.sector_id == sector_id,
            cls.tipo_comida_id == tipo_comida_id,
        )
        if excluir_id is not None:
            consulta = consulta.where(cls.id != excluir_id)
        return db.session.scalar(consulta) is not None

    # ------------------------------------------------------------------
    # Consumo y bloqueo del cupo
    # ------------------------------------------------------------------

    @classmethod
    def entregadas_hoy(cls, sector_id, tipo_comida_id) -> int:
        """Cuenta las comidas Regulares entregadas hoy para sector y comida.

        La entrega no guarda sector ni fecha local (su fecha y hora está en
        UTC sin zona), así que el período se toma de la fecha del pedido,
        que es el día al que pertenece la comida.
        """
        from app.database.models.authorization import AuthorizationDetail
        from app.database.models.delivery import DeliveryDetail
        from app.database.models.request import Request, RequestDetail
        from app.database.models.catalogues import RequestCondition

        hoy = datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).date()

        return int(db.session.scalar(
            db.select(func.count(DeliveryDetail.id))
            .join(
                AuthorizationDetail,
                DeliveryDetail.autorizacion_detalle_id == AuthorizationDetail.id,
            )
            .join(
                RequestDetail,
                AuthorizationDetail.pedido_detalle_id == RequestDetail.id,
            )
            .join(
                RequestCondition,
                RequestDetail.condicion_id == RequestCondition.id,
            )
            .join(Request, RequestDetail.pedido_id == Request.id)
            .where(
                RequestDetail.tipo_comida_id == tipo_comida_id,
                RequestCondition.nombre == "Regular",
                Request.sector_id == sector_id,
                Request.fecha == hoy,
            )
        ) or 0)

    @classmethod
    def cantidad_bloqueada(cls, sector_id: int, tipo_comida_id: int) -> int:
        """Cantidad del cupo bloqueando la fila (FOR UPDATE); 0 si no hay cupo."""
        cupo = db.session.scalar(
            db.select(cls)
            .where(cls.sector_id == sector_id, cls.tipo_comida_id == tipo_comida_id)
            .with_for_update()
        )
        return cupo.cantidad if cupo is not None else 0