"""Tablas de catálogo: valores predefinidos usados en todo el sistema."""
from app.extensions import db


class StaffType(db.Model):
    """Tipo de personal: Residente o Personal Fijo.

    El campo ``requiere_sector`` indica si el personal de este tipo debe
    tener un sector asignado. El tipo "residente" es estructural y no se
    puede modificar (ver ``es_residente``).
    """

    # ------------------------------------------------------------------
    # Constantes
    # ------------------------------------------------------------------

    # Nombre canónico del tipo estructural de residentes (inmutable).
    # Se compara en minúsculas porque la unicidad también lo es.
    RESIDENTE = "residente"

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "tipo_personal"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)
    requiere_sector = db.Column(db.Boolean, nullable=False, default=True)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    personal = db.relationship("Staff", back_populates="tipo_personal")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del tipo de personal para depuración."""
        return f"<TipoPersonal {self.nombre}>"

    # ------------------------------------------------------------------
    # Comportamiento propio
    # ------------------------------------------------------------------

    def es_residente(self) -> bool:
        """Indica si es el tipo estructural de residentes (inmutable)."""
        return self.nombre.strip().lower() == self.RESIDENTE

    # ------------------------------------------------------------------
    # Búsquedas por clave
    # ------------------------------------------------------------------

    @classmethod
    def find_by_id(cls, tipo_id: int):
        """Devuelve el tipo por id o None si no existe."""
        return db.session.get(cls, tipo_id)

    # ------------------------------------------------------------------
    # Listados
    # ------------------------------------------------------------------

    @classmethod
    def listado_ordenado(cls):
        """Select de todos los tipos ordenados por nombre."""
        return db.select(cls).order_by(cls.nombre)

    @classmethod
    def listar(cls):
        """Todos los registros, ordenados por nombre."""
        return db.session.scalars(cls.listado_ordenado()).all()

    @classmethod
    def listar_por_id(cls):
        """Todos los registros, ordenados por id."""
        return db.session.scalars(db.select(cls).order_by(cls.id)).all()

    @classmethod
    def filtrar(cls, filtros: dict, protegidos: set):
        """Construye la consulta filtrada de tipos de personal para el listado web."""
        consulta = cls.listado_ordenado()
        if filtros["nombre"]:
            consulta = consulta.where(
                db.func.lower(cls.nombre).contains(
                    filtros["nombre"].lower(), autoescape=True
                )
            )
        if filtros["requiere_sector"]:
            consulta = consulta.where(
                cls.requiere_sector.is_(filtros["requiere_sector"] == "1")
            )
        for clave in ("editable", "eliminable"):
            if filtros[clave] == "1" and protegidos:
                consulta = consulta.where(cls.id.not_in(protegidos))
            elif filtros[clave] == "0":
                consulta = consulta.where(cls.id.in_(protegidos))
        return consulta

    # ------------------------------------------------------------------
    # Persistencia con auditoría
    # ------------------------------------------------------------------

    @classmethod
    def crear_con_auditoria(cls, actor_id: int, nombre: str,
                            requiere_sector: bool) -> "StaffType":
        """Crea un tipo de personal, registra la auditoría y confirma."""
        from app.database.models.history import OperationHistory

        try:
            tipo = cls(nombre=nombre, requiere_sector=requiere_sector)
            db.session.add(tipo)
            db.session.flush()
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="tipo_personal",
                entidad_id=tipo.id,
                accion="crear",
                detalle={"nombre": nombre, "requiere_sector": requiere_sector},
            )
            db.session.commit()
            return tipo
        except Exception:
            db.session.rollback()
            raise

    def actualizar_con_auditoria(self, actor_id: int, diffs: dict) -> None:
        """Registra la modificación en auditoría y confirma la transacción."""
        from app.database.models.history import OperationHistory

        try:
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="tipo_personal",
                entidad_id=self.id,
                accion="actualizar",
                detalle=diffs,
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    def eliminar_con_auditoria(self, actor_id: int) -> None:
        """Elimina el tipo de personal, registra la auditoría y confirma."""
        from app.database.models.history import OperationHistory

        tipo_id = self.id
        nombre = self.nombre
        try:
            db.session.delete(self)
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="tipo_personal",
                entidad_id=tipo_id,
                accion="eliminar",
                detalle={"nombre": nombre},
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    # ------------------------------------------------------------------
    # Validaciones
    # ------------------------------------------------------------------

    @classmethod
    def existe_con_nombre(cls, nombre: str, excluir_id=None) -> bool:
        """Unicidad case-insensitive (portable a SQLite y Postgres).

        Args:
            nombre: Nombre a verificar.
            excluir_id: Id de un registro a ignorar (útil al editar).

        Returns:
            True si otro tipo ya usa ese nombre.
        """
        consulta = db.select(cls).where(
            db.func.lower(cls.nombre) == nombre.lower())
        if excluir_id is not None:
            consulta = consulta.where(cls.id != excluir_id)
        return db.session.scalar(consulta) is not None

    # ------------------------------------------------------------------
    # Relaciones que impiden la baja
    # ------------------------------------------------------------------

    @classmethod
    def ids_en_uso(cls):
        """IDs con personal asociado (para deshabilitar el borrado en la UI)."""
        from app.database.models.staff import Staff

        return set(db.session.scalars(
            db.select(Staff.tipo_personal_id).distinct()))


class MenuType(db.Model):
    """Tipo de menú: General, Vegetariano o Celíaco."""

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "tipo_menu"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    personal = db.relationship("Staff", back_populates="tipo_menu")
    pedido_detalles = db.relationship("RequestDetail", back_populates="tipo_menu")
    entrega_detalles = db.relationship("DeliveryDetail", back_populates="tipo_menu")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del tipo de menú para depuración."""
        return f"<TipoMenu {self.nombre}>"

    # ------------------------------------------------------------------
    # Búsquedas por clave
    # ------------------------------------------------------------------

    @classmethod
    def find_by_id(cls, tipo_id: int):
        """Devuelve el tipo por id o None si no existe."""
        return db.session.get(cls, tipo_id)

    # ------------------------------------------------------------------
    # Listados
    # ------------------------------------------------------------------

    @classmethod
    def listado_ordenado(cls):
        """Select de todos los tipos ordenados por nombre."""
        return db.select(cls).order_by(cls.nombre)

    @classmethod
    def listar(cls):
        """Todos los registros, ordenados por nombre."""
        return db.session.scalars(cls.listado_ordenado()).all()

    @classmethod
    def listar_por_id(cls):
        """Todos los registros, ordenados por id."""
        return db.session.scalars(db.select(cls).order_by(cls.id)).all()

    @classmethod
    def filtrar(cls, filtros: dict, ids_no_eliminables: set):
        """Construye la consulta filtrada de tipos de menú para el listado web."""
        consulta = cls.listado_ordenado()
        if filtros["nombre"]:
            consulta = consulta.where(
                db.func.lower(cls.nombre).contains(
                    filtros["nombre"].lower(), autoescape=True
                )
            )
        if filtros["eliminable"] == "1" and ids_no_eliminables:
            consulta = consulta.where(cls.id.not_in(ids_no_eliminables))
        elif filtros["eliminable"] == "0":
            consulta = consulta.where(cls.id.in_(ids_no_eliminables))
        return consulta

    # ------------------------------------------------------------------
    # Persistencia con auditoría
    # ------------------------------------------------------------------

    @classmethod
    def crear_con_auditoria(cls, actor_id: int, nombre: str) -> "MenuType":
        """Crea un tipo de menú, registra la auditoría y confirma."""
        from app.database.models.history import OperationHistory

        try:
            tipo = cls(nombre=nombre)
            db.session.add(tipo)
            db.session.flush()
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="tipo_menu",
                entidad_id=tipo.id,
                accion="crear",
                detalle={"nombre": nombre},
            )
            db.session.commit()
            return tipo
        except Exception:
            db.session.rollback()
            raise

    def actualizar_con_auditoria(self, actor_id: int, anterior: str,
                                 nuevo: str) -> None:
        """Actualiza el nombre, registra la auditoría y confirma."""
        from app.database.models.history import OperationHistory

        self.nombre = nuevo
        try:
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="tipo_menu",
                entidad_id=self.id,
                accion="actualizar",
                detalle={"nombre": {"anterior": anterior, "nuevo": nuevo}},
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    def eliminar_con_auditoria(self, actor_id: int) -> None:
        """Elimina el tipo de menú, registra la auditoría y confirma."""
        from app.database.models.history import OperationHistory

        tipo_id = self.id
        nombre = self.nombre
        try:
            db.session.delete(self)
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="tipo_menu",
                entidad_id=tipo_id,
                accion="eliminar",
                detalle={"nombre": nombre},
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    # ------------------------------------------------------------------
    # Validaciones
    # ------------------------------------------------------------------

    @classmethod
    def existe_con_nombre(cls, nombre: str, excluir_id=None) -> bool:
        """Unicidad case-insensitive (portable a SQLite y Postgres).

        Args:
            nombre: Nombre a verificar.
            excluir_id: Id de un registro a ignorar (útil al editar).

        Returns:
            True si otro tipo ya usa ese nombre.
        """
        consulta = db.select(cls).where(
            db.func.lower(cls.nombre) == nombre.lower())
        if excluir_id is not None:
            consulta = consulta.where(cls.id != excluir_id)
        return db.session.scalar(consulta) is not None

    # ------------------------------------------------------------------
    # Relaciones que impiden la baja
    # ------------------------------------------------------------------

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
        """Cuenta referencias por módulo para el mensaje de borrado.

        Args:
            tipo_id: Id del tipo de menú a consultar.

        Returns:
            Diccionario con las cantidades de ``personal``, ``pedidos`` y
            ``entregas`` que referencian al tipo.
        """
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


class FoodType(db.Model):
    """Tipo de comida: Desayuno, Almuerzo, Merienda o Cena."""

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "tipo_comida"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    cupos = db.relationship("Quota", back_populates="tipo_comida")
    pedido_detalles = db.relationship("RequestDetail", back_populates="tipo_comida")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del tipo de comida para depuración."""
        return f"<TipoComida {self.nombre}>"

    # ------------------------------------------------------------------
    # Búsquedas
    # ------------------------------------------------------------------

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
    def find_by_names(cls, nombres) -> list["FoodType"]:
        """Tipos de comida cuyos nombres están en ``nombres``."""
        if not nombres:
            return []
        return db.session.scalars(db.select(cls).where(cls.nombre.in_(nombres))).all()

    @classmethod
    def find_by_id(cls, tipo_id: int):
        """Devuelve el tipo de comida por id o None si no existe."""
        return db.session.get(cls, tipo_id)

    # ------------------------------------------------------------------
    # Listados
    # ------------------------------------------------------------------

    @classmethod
    def listar(cls):
        """Todos los registros, ordenados por nombre."""
        return db.session.scalars(db.select(cls).order_by(cls.nombre)).all()


class RequestState(db.Model):
    """Estado de un pedido: Confirmado, Autorizado o Rechazado."""

    CONFIRMADO = "Confirmado"
    AUTORIZADO = "Autorizado"
    RECHAZADO = "Rechazado"
    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "estado_pedido"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    pedidos = db.relationship("Request", back_populates="estado_pedido")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible del estado para depuración."""
        return f"<EstadoPedido {self.nombre}>"

    # ------------------------------------------------------------------
    # Búsquedas por clave
    # ------------------------------------------------------------------

    @classmethod
    def find_by_name(cls, nombre: str):
        """Devuelve el registro con ese nombre exacto o None."""
        return db.session.scalar(db.select(cls).where(cls.nombre == nombre))


class RequestCondition(db.Model):
    """Condición de una solicitud dentro de un pedido: Regular o Excepción."""

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "condicion_solicitud"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    pedido_detalles = db.relationship(
        "RequestDetail", back_populates="condicion")

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible de la condición para depuración."""
        return f"<CondicionSolicitud {self.nombre}>"

    # ------------------------------------------------------------------
    # Búsquedas por clave
    # ------------------------------------------------------------------

    @classmethod
    def find_by_name(cls, nombre: str):
        """Devuelve el registro con ese nombre exacto o None."""
        return db.session.scalar(db.select(cls).where(cls.nombre == nombre))