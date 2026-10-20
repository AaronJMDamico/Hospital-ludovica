"""Tablas de catálogo: valores predefinidos usados en todo el sistema."""
from app.extensions import db


class StaffType(db.Model):
    """Tipo de personal: Residente o Personal Fijo."""

    __tablename__ = "tipo_personal"

    # Nombre canónico del tipo estructural de residentes (inmutable).
    # Se compara en minúsculas porque la unicidad también lo es.
    RESIDENTE = "residente"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)
    requiere_sector = db.Column(db.Boolean, nullable=False, default=True)

    personal = db.relationship("Staff", back_populates="tipo_personal")

    def es_residente(self) -> bool:
        """Indica si es el tipo estructural de residentes (inmutable)."""
        return self.nombre.strip().lower() == self.RESIDENTE

    def __repr__(self):
        return f"<TipoPersonal {self.nombre}>"

    @classmethod
    def listado_ordenado(cls):
        """Select de todos los tipos ordenados por nombre."""
        return db.select(cls).order_by(cls.nombre)

    @classmethod
    def find_by_id(cls, tipo_id: int):
        """Devuelve el tipo por id o None si no existe."""
        return db.session.get(cls, tipo_id)

    @classmethod
    def ids_en_uso(cls):
        """IDs con personal asociado (para deshabilitar el borrado en la UI)."""
        from app.database.models.staff import Staff

        return set(db.session.scalars(
            db.select(Staff.tipo_personal_id).distinct()))

    @classmethod
    def existe_con_nombre(cls, nombre: str, excluir_id=None) -> bool:
        """Unicidad case-insensitive (portable a SQLite y Postgres)."""
        consulta = db.select(cls).where(
            db.func.lower(cls.nombre) == nombre.lower())
        if excluir_id is not None:
            consulta = consulta.where(cls.id != excluir_id)
        return db.session.scalar(consulta) is not None

    @classmethod
    def listar(cls):
        """Todos los registros, ordenados por nombre."""
        return db.session.scalars(cls.listado_ordenado()).all()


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

    @classmethod
    def listado_ordenado(cls):
        """Select de todos los tipos ordenados por nombre."""
        return db.select(cls).order_by(cls.nombre)

    @classmethod
    def find_by_id(cls, tipo_id: int):
        """Devuelve el tipo por id o None si no existe."""
        return db.session.get(cls, tipo_id)

    @classmethod
    def existe_con_nombre(cls, nombre: str, excluir_id=None) -> bool:
        """Unicidad case-insensitive (portable a SQLite y Postgres)."""
        consulta = db.select(cls).where(
            db.func.lower(cls.nombre) == nombre.lower())
        if excluir_id is not None:
            consulta = consulta.where(cls.id != excluir_id)
        return db.session.scalar(consulta) is not None

    @classmethod
    def ids_en_uso(cls):
        """IDs referenciados en personal, pedidos o entregas.

        Se usa para deshabilitar el borrado en la UI; el servicio
        verifica además cada módulo por separado para el mensaje.
        """
        from app.database.models.delivery import DeliveryDetail
        from app.database.models.request import RequestDetail
        from app.database.models.staff import Staff

        ids = set(db.session.scalars(
            db.select(Staff.tipo_menu_id).distinct()))
        ids |= set(db.session.scalars(
            db.select(RequestDetail.tipo_menu_id).distinct()))
        ids |= set(db.session.scalars(
            db.select(DeliveryDetail.tipo_menu_id).distinct()))
        return ids

    @classmethod
    def usos(cls, tipo_id: int):
        """Cuenta referencias por módulo para el mensaje de borrado."""
        from app.database.models.delivery import DeliveryDetail
        from app.database.models.request import RequestDetail
        from app.database.models.staff import Staff

        return {
            "personal": db.session.scalar(db.select(db.func.count(Staff.id)).where(
                Staff.tipo_menu_id == tipo_id)),
            "pedidos": db.session.scalar(db.select(db.func.count(RequestDetail.id)).where(
                RequestDetail.tipo_menu_id == tipo_id)),
            "entregas": db.session.scalar(db.select(db.func.count(DeliveryDetail.id)).where(
                DeliveryDetail.tipo_menu_id == tipo_id)),
        }

    @classmethod
    def listar(cls):
        """Todos los registros, ordenados por nombre."""
        return db.session.scalars(cls.listado_ordenado()).all()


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

    @classmethod
    def por_nombre(cls, nombre):
        """Devuelve el tipo con ese nombre (ignora mayúsculas y espacios),
        o None si no es texto o no existe."""
        if not isinstance(nombre, str):
            return None
        return db.session.scalar(
            db.select(cls).where(
                db.func.lower(cls.nombre) == nombre.strip().lower()
            )
        )

    @classmethod
    def listar(cls):
        """Todos los registros, ordenados por nombre."""
        return db.session.scalars(db.select(cls).order_by(cls.nombre)).all()

    @classmethod
    def find_by_names(cls, nombres) -> list["FoodType"]:
        """Tipos de comida cuyos nombres están en ``nombres``."""
        if not nombres:
            return []
        return db.session.scalars(db.select(cls).where(cls.nombre.in_(nombres))).all()


class RequestState(db.Model):
    """Estado de un pedido: Confirmado, Autorizado o Rechazado."""

    __tablename__ = "estado_pedido"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    pedidos = db.relationship("Request", back_populates="estado_pedido")

    @classmethod
    def find_by_name(cls, nombre: str):
        """Devuelve el registro con ese nombre exacto o None."""
        return db.session.scalar(db.select(cls).where(cls.nombre == nombre))

    def __repr__(self):
        return f"<EstadoPedido {self.nombre}>"


class RequestCondition(db.Model):
    """Condición de una solicitud dentro de un pedido: Regular o Excepción."""

    __tablename__ = "condicion_solicitud"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    pedido_detalles = db.relationship(
        "RequestDetail", back_populates="condicion")

    @classmethod
    def find_by_name(cls, nombre: str):
        """Devuelve el registro con ese nombre exacto o None."""
        return db.session.scalar(db.select(cls).where(cls.nombre == nombre))

    def __repr__(self):
        return f"<CondicionSolicitud {self.nombre}>"
