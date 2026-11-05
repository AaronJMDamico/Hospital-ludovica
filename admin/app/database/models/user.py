"""Modelo de usuarios de la aplicación privada y las interfaces operativas."""
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


class User(db.Model):
    """Usuario que accede al sistema con un rol y permisos determinados.

    Nota: se agrega ``password_hash``, que no figura en el diseño original,
    porque la consigna exige almacenar la contraseña mediante hash seguro
    y nunca en texto plano; sin este campo no es posible implementar login.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "usuario"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    nombre = db.Column(db.String(80), nullable=False)
    apellido = db.Column(db.String(80), nullable=False)
    dni = db.Column(db.String(10), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=lambda: datetime.now(timezone.utc))

    rol_id = db.Column(db.Integer, db.ForeignKey("rol.id"), nullable=False)
    sector_id = db.Column(db.Integer, db.ForeignKey("sector.id"), nullable=True)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    rol = db.relationship("Role", back_populates="usuarios")
    sector = db.relationship("Sector", back_populates="usuarios")
    personal = db.relationship(
        "Staff", back_populates="usuario", uselist=False)
    tokens = db.relationship(
        "AccessToken", back_populates="usuario", cascade="all, delete-orphan"
    )
    pedidos_creados = db.relationship(
        "Request", back_populates="creado_por", foreign_keys="Request.creado_por_id"
    )
    pedidos_modificados = db.relationship(
        "Request",
        back_populates="modificado_por",
        foreign_keys="Request.modificado_por_id",
    )
    autorizaciones = db.relationship("Authorization", back_populates="usuario")
    entregas = db.relationship("Delivery", back_populates="usuario")
    historial = db.relationship("OperationHistory", back_populates="usuario")

    # ------------------------------------------------------------------
    # Construcción y representación
    # ------------------------------------------------------------------

    def __init__(self, email: str, nombre: str, apellido: str, dni: str, password,
                 activo: bool = True, rol_id: int = None, sector_id: int = None):
        """Inicializa un nuevo usuario con los datos proporcionados."""
        self.email = email
        self.nombre = nombre
        self.apellido = apellido
        self.dni = dni
        self.set_password(password)
        self.activo = activo
        self.rol_id = rol_id
        self.sector_id = sector_id

    def __repr__(self) -> str:
        """Representación legible del usuario para depuración."""
        return f"<User {self.email}>"

    # ------------------------------------------------------------------
    # Contraseña
    # ------------------------------------------------------------------

    def set_password(self, password: str) -> None:
        """Genera un hash seguro de la contraseña."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verifica si la contraseña proporcionada coincide con el hash almacenado."""
        return check_password_hash(self.password_hash, password)

    # ------------------------------------------------------------------
    # Permisos
    # ------------------------------------------------------------------

    def permission_names(self) -> frozenset[str]:
        """Nombres de los permisos del rol (se consulta una vez por request)."""
        if not hasattr(self, "_permisos_cache"):
            from app.database.models.permission import Permission
            from app.database.models.role import RolePermission
            stmt = (
                db.select(Permission.nombre)
                .join(RolePermission, RolePermission.permiso_id == Permission.id)
                .where(RolePermission.rol_id == self.rol_id)
            )
            self._permisos_cache = frozenset(db.session.scalars(stmt))
        return self._permisos_cache

    def has_permission(self, nombre: str) -> bool:
        """Indica si el rol del usuario incluye el permiso ``nombre``."""
        return nombre in self.permission_names()

    # ------------------------------------------------------------------
    # Persistencia (alta, guardado y baja)
    # ------------------------------------------------------------------

    @classmethod
    def create(cls, email: str, nombre: str, apellido: str, dni: str,
               password: str, rol_id: int, sector_id: int = None,
               activo: bool = True) -> "User":
        """Crea un nuevo usuario y lo guarda en la base de datos."""
        user = cls(
            email=email,
            nombre=nombre,
            apellido=apellido,
            dni=dni,
            password=password,
            activo=activo,
            rol_id=rol_id,
            sector_id=sector_id,
        )
        db.session.add(user)
        user.save()
        return user

    def save(self) -> None:
        """Confirma la transacción y hace rollback si falla."""
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    def delete(self) -> None:
        """Elimina al usuario y confirma la transacción."""
        db.session.delete(self)
        self.save()

    # ------------------------------------------------------------------
    # Búsquedas por clave (un solo usuario)
    # ------------------------------------------------------------------

    @classmethod
    def find_by_id(cls, user_id: int) -> "User | None":
        """Busca un usuario por ID."""
        return db.session.get(cls, user_id)

    @classmethod
    def find_by_email(cls, email: str) -> "User | None":
        """Busca un usuario por email (ya normalizado)."""
        return db.session.execute(db.select(cls).filter_by(email=email)).scalar_one_or_none()

    @classmethod
    def find_by_dni(cls, dni: str) -> "User | None":
        """Busca un usuario por DNI."""
        return db.session.execute(db.select(cls).filter_by(dni=dni)).scalar_one_or_none()

    # ------------------------------------------------------------------
    # Listados y búsquedas múltiples
    # ------------------------------------------------------------------

    @classmethod
    def search(cls,
               filters: dict,
               sort: str = "apellido",
               direction: str = "asc",
               page: int = 1,
               per_page: int = 10):
        """Lista usuarios con filtros combinables, orden y paginación."""

        def like(column, text):
            """Arma una condición ``ILIKE`` escapando comodines de SQL."""
            safe = text.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
            return column.ilike(f"%{safe}%", escape="\\")

        stmt = db.select(cls)
        if filters.get("email"):
            stmt = stmt.where(like(cls.email, filters["email"]))
        if filters.get("nombre"):
            stmt = stmt.where(db.or_(like(cls.nombre, filters["nombre"]),
                                     like(cls.apellido, filters["nombre"])))
        if filters.get("dni"):
            stmt = stmt.where(like(cls.dni, filters["dni"]))
        if filters.get("activo") is not None:
            stmt = stmt.where(cls.activo.is_(filters["activo"]))
        if filters.get("rol_id"):
            stmt = stmt.where(cls.rol_id == filters["rol_id"])
        if filters.get("sector_id"):
            stmt = stmt.where(cls.sector_id == filters["sector_id"])

        columns = {
            "apellido": cls.apellido,
            "email": cls.email,
            "dni": cls.dni,
            "activo": cls.activo,
            "fecha_creacion": cls.fecha_creacion,
        }  # lista blanca
        column = columns.get(sort, cls.apellido)
        order_columns = (cls.apellido, cls.nombre) if sort == "apellido" else (column,)
        ordering = [
            order_column.desc() if direction == "desc" else order_column.asc()
            for order_column in order_columns
        ]
        stmt = stmt.order_by(*ordering, cls.id.asc())

        return db.paginate(stmt,
                           page=max(page, 1),
                           per_page=per_page,
                           error_out=False)

    @classmethod
    def find_by_ids(cls, ids) -> list["User"]:
        """Devuelve los usuarios cuyos IDs están en ``ids``."""
        if not ids:
            return []
        return db.session.scalars(db.select(cls).where(cls.id.in_(ids))).all()

    # ------------------------------------------------------------------
    # Consultas por rol y sector
    # ------------------------------------------------------------------

    @classmethod
    def count_active_by_role(cls, nombre_rol: str) -> int:
        """Cuenta los usuarios activos que tienen el rol indicado."""
        return db.session.scalar(
            db.select(db.func.count(cls.id)).where(
                cls.rol.has(nombre=nombre_rol),
                cls.activo.is_(True),
            )
        )

    @classmethod
    def find_available_by_role(cls, nombre_rol: str, sector_id: int | None = None) -> list["User"]:
        """Usuarios del rol sin sector, o ya asignados a ``sector_id``."""
        sin_sector = cls.sector_id.is_(None)
        condicion = (
            db.or_(sin_sector, cls.sector_id == sector_id)
            if sector_id is not None else sin_sector
        )
        stmt = (
            db.select(cls)
            .where(cls.rol.has(nombre=nombre_rol), condicion)
            .order_by(cls.apellido, cls.nombre, cls.id)
        )
        return db.session.scalars(stmt).all()

    @classmethod
    def find_with_sector_by_role(cls, nombre_rol: str) -> list["User"]:
        """Usuarios del rol que tienen un sector asignado."""
        stmt = (
            db.select(cls)
            .where(cls.rol.has(nombre=nombre_rol), cls.sector_id.is_not(None))
            .order_by(cls.apellido, cls.nombre, cls.id)
        )
        return db.session.scalars(stmt).all()

    # ------------------------------------------------------------------
    # Relación con el personal
    # ------------------------------------------------------------------

    @classmethod
    def listar_disponibles_para_personal(cls, staff_id: int | None = None) -> list["User"]:
        """Usuarios sin personal asociado, más el que ya tiene ese personal.

        Se usa en el formulario de personal para elegir la cuenta de usuario
        vinculada. Con ``staff_id`` incluye también al usuario ya asignado a
        esa persona, para que siga apareciendo al editarla.
        """
        from app.database.models.staff import Staff  # import local: evita ciclo

        return db.session.scalars(
            db.select(cls)
            .outerjoin(Staff, Staff.usuario_id == cls.id)
            .where(db.or_(Staff.id.is_(None), Staff.id == staff_id))
            .order_by(cls.apellido, cls.nombre)
        ).all()

    # ------------------------------------------------------------------
    # Relaciones que impiden la baja
    # ------------------------------------------------------------------

    def associations(self) -> list[str]:
        """Nombres de las asociaciones que impiden eliminar al usuario."""
        cls = type(self)
        condiciones = (
            ("pedidos creados", cls.pedidos_creados.any()),
            ("pedidos modificados", cls.pedidos_modificados.any()),
            ("autorizaciones", cls.autorizaciones.any()),
            ("entregas", cls.entregas.any()),
            ("operaciones de auditoría", cls.historial.any()),
            ("un registro de personal vinculado", cls.personal.has()),
        )
        return [
            nombre
            for nombre, condicion in condiciones
            if db.session.scalar(
                db.select(cls.id).where(cls.id == self.id, condicion)
            )
        ]