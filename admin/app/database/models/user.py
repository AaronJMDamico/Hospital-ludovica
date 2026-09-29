"""Modelo de usuarios de la aplicación privada y las interfaces operativas."""
from datetime import datetime, timezone
from app.extensions import db
from werkzeug.security import generate_password_hash, check_password_hash


class User(db.Model):
    """Usuario que accede al sistema con un rol y permisos determinados.

    Nota: se agrega ``password_hash``, que no figura en el diseño original,
    porque la consigna exige almacenar la contraseña mediante hash seguro
    y nunca en texto plano; sin este campo no es posible implementar login.
    """

    __tablename__ = "usuario"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    nombre = db.Column(db.String(80), nullable=False)
    apellido = db.Column(db.String(80), nullable=False)
    dni = db.Column(db.String(10), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)

    fecha_creacion = db.Column(db.DateTime, default=datetime.now(timezone.utc), nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=datetime.now(timezone.utc))

    rol_id = db.Column(db.Integer, db.ForeignKey("rol.id"), nullable=False)
    sector_id = db.Column(db.Integer, db.ForeignKey("sector.id"), nullable=True)

    rol = db.relationship("Rol", back_populates="usuarios")
    sector = db.relationship("Sector", back_populates="usuarios")
    personal = db.relationship("Personal", back_populates="usuario", uselist=False)
    tokens = db.relationship(
        "TokenAcceso", back_populates="usuario", cascade="all, delete-orphan"
    )
    pedidos_creados = db.relationship(
        "Pedido", back_populates="creado_por", foreign_keys="Pedido.creado_por_id"
    )
    pedidos_modificados = db.relationship(
        "Pedido",
        back_populates="modificado_por",
        foreign_keys="Pedido.modificado_por_id",
    )
    autorizaciones = db.relationship("Autorizacion", back_populates="usuario")
    entregas = db.relationship("Entrega", back_populates="usuario")
    historial = db.relationship("HistorialOperacion", back_populates="usuario")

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

    def set_password(self, password: str) -> None:
        """Genera un hash seguro de la contraseña."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verifica si la contraseña proporcionada coincide con el hash almacenado."""
        return check_password_hash(self.password_hash, password)

    @classmethod
    def create(cls, email: str, nombre: str, apellido: str, dni: str, password: str, rol_id: int, sector_id: int = None) -> "User":
        """Crea un nuevo usuario y lo guarda en la base de datos."""
        user = cls(
            email=email,
            nombre=nombre,
            apellido=apellido,
            dni=dni,
            password=password,
            rol_id=rol_id,
            sector_id=sector_id,
        )
        db.session.add(user)
        db.session.commit()
        return user

    @classmethod
    def find_by_email(cls, email: str) -> "User | None":
        """Busca un usuario por email (ya normalizado)."""
        return db.session.execute(db.select(cls).filter_by(email=email)).scalar_one_or_none()

    def __repr__(self) -> str:
        return f'<User {self.email}>'