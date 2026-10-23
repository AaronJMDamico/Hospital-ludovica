"""Modelo del personal del hospital que puede incluirse en pedidos de comida."""
from datetime import datetime, timezone

from sqlalchemy.orm import joinedload, selectinload

from app.database.models.history import OperationHistory
from app.extensions import db


class Staff(db.Model):
    """Persona del hospital que puede ser incorporada a pedidos de comida.

    No necesariamente tiene una cuenta de usuario asociada: representa a
    quien recibe la comida, no a quien opera el sistema.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "personal"

    id = db.Column(db.Integer, primary_key=True)
    dni = db.Column(db.String(10), unique=True, nullable=False)
    nombre = db.Column(db.String(80), nullable=False)
    apellido = db.Column(db.String(80), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=lambda: datetime.now(timezone.utc))

    tipo_personal_id = db.Column(
        db.Integer, db.ForeignKey("tipo_personal.id"), nullable=False
    )
    tipo_menu_id = db.Column(
        db.Integer, db.ForeignKey("tipo_menu.id"), nullable=False)
    sector_id = db.Column(
        db.Integer, db.ForeignKey("sector.id"), nullable=True)
    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), unique=True, nullable=True
    )

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    tipo_personal = db.relationship("StaffType", back_populates="personal")
    tipo_menu = db.relationship("MenuType", back_populates="personal")
    sector = db.relationship("Sector", back_populates="personal")
    usuario = db.relationship("User", back_populates="personal")

    pedido_detalles = db.relationship("RequestDetail", back_populates="persona")
    entregas_retiradas = db.relationship("Delivery", back_populates="responsable")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        """Representación legible de la persona para depuración."""
        return f"<Personal {self.apellido}, {self.nombre} ({self.dni})>"

    # ------------------------------------------------------------------
    # Persistencia (alta, modificación y baja)
    # ------------------------------------------------------------------
    def save(self) -> None:
        """Confirma la transacción y hace rollback si falla."""
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    def alta(self, actor_id: int) -> None:
        """Alta individual: inserta, audita y confirma. Si falla, rollback y relanza."""
        try:
            self._insertar(actor_id, "crear")
        except Exception:
            db.session.rollback()
            raise
        self.save()

    def actualizar(self, *, nombre, apellido, dni, tipo_personal_id,
                   tipo_menu_id, sector_id, usuario_id, activo) -> None:
        """Actualiza los datos y confirma. Si falla, hace rollback y relanza."""
        self.nombre = nombre.strip()
        self.apellido = apellido.strip()
        self.dni = dni.strip()
        self.tipo_personal_id = tipo_personal_id
        self.tipo_menu_id = tipo_menu_id
        self.sector_id = sector_id or None
        self.usuario_id = usuario_id or None
        self.activo = bool(activo)
        self.save()

    def dar_de_baja(self) -> None:
        """Baja lógica. Si falla, hace rollback y relanza."""
        self.activo = False
        self.save()

    # ------------------------------------------------------------------
    # Importación en lote
    # ------------------------------------------------------------------

    def alta_en_lote(self, actor_id: int) -> None:
        """Alta dentro de una importación: usa un savepoint y NO confirma.

        Si falla, revierte solo esta fila y relanza la excepción.
        """
        with db.session.begin_nested():
            self._insertar(actor_id, "importar")

    @staticmethod
    def confirmar_lote() -> None:
        """Confirma la transacción de una importación. Si falla, rollback y relanza."""
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    def _insertar(self, actor_id: int, accion: str) -> None:
        """Agrega la persona a la sesión y registra la operación en el historial.

        No confirma: lo decide quien la llama (``alta`` o ``alta_en_lote``).
        """
        db.session.add(self)
        db.session.flush()
        OperationHistory.registrar(
            usuario_id=actor_id,
            entidad="personal",
            entidad_id=self.id,
            accion=accion,
            detalle={
                "dni": self.dni,
                "tipo_personal_id": self.tipo_personal_id,
                "tipo_menu_id": self.tipo_menu_id,
                "sector_id": self.sector_id,
            },
        )

    # ------------------------------------------------------------------
    # Búsquedas por clave (una sola persona)
    # ------------------------------------------------------------------

    @classmethod
    def obtener(cls, staff_id: int) -> "Staff | None":
        """Devuelve el personal o None si no existe."""
        return db.session.get(cls, staff_id)

    @classmethod
    def obtener_o_404(cls, staff_id: int) -> "Staff":
        """Devuelve el personal o corta con 404 si no existe."""
        return db.get_or_404(cls, staff_id)

    # ------------------------------------------------------------------
    # Validaciones de unicidad
    # ------------------------------------------------------------------

    @classmethod
    def dni_en_uso(cls, dni: str, excluir_id: int | None = None) -> bool:
        """True si otro miembro del personal ya usa ese DNI."""
        consulta = db.select(cls).where(cls.dni == dni)
        if excluir_id is not None:
            consulta = consulta.where(cls.id != excluir_id)
        return db.session.scalars(consulta).first() is not None

    @classmethod
    def usuario_en_uso(cls, usuario_id: int, excluir_id: int | None = None) -> bool:
        """True si ese usuario ya está asociado a otra persona."""
        consulta = db.select(cls).where(cls.usuario_id == usuario_id)
        if excluir_id is not None:
            consulta = consulta.where(cls.id != excluir_id)
        return db.session.scalars(consulta).first() is not None

    # ------------------------------------------------------------------
    # Listados y búsquedas múltiples
    # ------------------------------------------------------------------

    @classmethod
    def listar(cls, filters: dict, per_page: int):
        """Página de personal según filtros ya validados (búsqueda, filtros, orden)."""
        columnas_orden = {
            "apellido": (cls.apellido, cls.nombre),
            "dni": (cls.dni,),
            "fecha": (cls.fecha_creacion,),
        }
        stmt = db.select(cls).options(
            joinedload(cls.tipo_personal),
            joinedload(cls.tipo_menu),
            joinedload(cls.sector),
        )

        if filters["dni"]:
            stmt = stmt.where(cls.dni.contains(filters["dni"], autoescape=True))
        for termino in filters["q"].split():
            stmt = stmt.where(
                db.or_(
                    cls.nombre.icontains(termino, autoescape=True),
                    cls.apellido.icontains(termino, autoescape=True),
                )
            )
        if filters["sector_id"] is not None:
            stmt = stmt.where(cls.sector_id == filters["sector_id"])
        if filters["tipo_personal_id"] is not None:
            stmt = stmt.where(cls.tipo_personal_id == filters["tipo_personal_id"])
        if filters["estado"] == "activo":
            stmt = stmt.where(cls.activo.is_(True))
        elif filters["estado"] == "inactivo":
            stmt = stmt.where(cls.activo.is_(False))

        descendente = filters["dir"] == "desc"
        orden = [c.desc() if descendente else c.asc()
                 for c in columnas_orden[filters["sort"]]]
        stmt = stmt.order_by(*orden, cls.id)

        return db.paginate(stmt, page=filters["page"], per_page=per_page,
                           error_out=False)

    @classmethod
    def find_by_ids(cls, ids) -> list["Staff"]:
        """Personal cuyos IDs están en ``ids``, con su tipo cargado."""
        if not ids:
            return []
        return db.session.scalars(
            db.select(cls)
            .where(cls.id.in_(ids))
            .options(selectinload(cls.tipo_personal))
        ).all()

    @classmethod
    def find_available_by_sector(cls, sector_id: int) -> list["Staff"]:
        """Personal activo fijo del sector más residentes activos."""
        return db.session.scalars(
            db.select(cls)
            .where(
                cls.activo.is_(True),
                db.or_(
                    db.and_(
                        cls.tipo_personal.has(requiere_sector=True),
                        cls.sector_id == sector_id,
                    ),
                    db.and_(
                        cls.tipo_personal.has(nombre="residente"),
                        cls.sector_id.is_(None),
                    ),
                ),
            )
            .options(selectinload(cls.tipo_personal), selectinload(cls.tipo_menu))
            .order_by(cls.apellido, cls.nombre, cls.id)
        ).all()
