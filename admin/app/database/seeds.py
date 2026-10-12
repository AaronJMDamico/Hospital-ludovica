"""Script de inicialización (seeding) de datos por defecto del sistema.

Este módulo es el único responsable de crear y confirmar (``commit``) los
datos iniciales del sistema: catálogos fijos, roles y permisos base,
sectores de ejemplo, la fila única de ``Configuration`` y un usuario
Administrador inicial para poder acceder por primera vez a la aplicación
privada.

Los modelos (``app/models/*.py``) no deben decidir cuándo persistir datos
por su cuenta: esa responsabilidad se concentra acá, de forma explícita y
auditable. Cada función de seed es idempotente: puede ejecutarse varias
veces (por ejemplo en cada deploy) sin duplicar registros, porque siempre
verifica primero si el dato ya existe antes de insertarlo.

Uso típico (ajustar el import del factory de la app según el proyecto)::

    from web import create_app
    from app.extensions import db
    from app.seeds import run_seeds

    app = create_app()
    with app.app_context():
        run_seeds()

También puede exponerse como comando de Flask CLI, por ejemplo::

    @app.cli.command("seed")
    def seed_command():
        run_seeds()
"""


from app.database.models.catalogues import (
    FoodType,
    MenuType,
    RequestCondition,
    RequestState,
    StaffType,
)
from app.database.models.configuration import Configuration
from app.database.models.permission import Permission
from app.database.models.role import Role, RolePermission
from app.database.models.sector import Sector
from app.database.models.user import User
from app.extensions import db

# ---------------------------------------------------------------------------
# Datos por defecto
# ---------------------------------------------------------------------------

TIPOS_PERSONAL = [
    # (nombre, requiere_sector)
    ("Residente", False),
    ("Personal Fijo", True),
]

TIPOS_MENU = ["General", "Vegetariano", "Celiaco"]

TIPOS_COMIDA = ["Desayuno", "Almuerzo", "Merienda", "Cena"]

ESTADOS_PEDIDO = ["Confirmado", "Autorizado", "Rechazado"]

CONDICIONES_SOLICITUD = ["Regular", "Excepcion"]

# Sectores de ejemplo tomados textualmente de la consigna (Etapa 1, nota [*2]).
# La consigna permite instanciar solo algunos o la totalidad; se cargan todos
# para no tener que elegir un subconjunto arbitrario.
SECTORES = [
    "Medicos Internos",
    "Medicos De Guardia (Urg)",
    "Quirofano",
    "Equipo De Guardia",
    "Intendencia",
    "Policia",
    "Mantenimiento",
    "Electricidad",
    "Conmutador",
    "Admision De Camas",
    "Prep De Materiales",
    "Laboratorio De Guardia",
    "Economia Y Gestion",
    "Hemoterapia",
    "Secretarias De Guardia Estadistica",
    "Rayos",
    "Esterilizacion",
    "Ssp",
    "Mensajeria",
    "Ate",
    "Limpieza",
    "Cefli",
    "Lavadero",
    "Salud Mental",
    "Quirofano Cardiovascular",
    "Alimentacion",
    "Direccion",
    "Deposito Central",
    "Alegria Intensiva",
    "Estadistica",
    "Neurocirugia",
    "Hermanas",
    "Residentes Jefes",
    "Niño Sano 63 Y 16",
    "Genetica Idip",
]

# Roles del sistema (Etapa 1, sección "Roles del sistema").
ROLES = ["Administrador", "Jefe de Servicio",
         "Servicio de Alimentacion", "Sector Comedor"]

# Permisos base siguiendo el patrón modulo_accion propuesto en la consigna.
# Se listan los módulos de la Etapa 1; se pueden ampliar en la Etapa 2 sin
# afectar los ya creados, ya que la carga es idempotente.
MODULOS_CON_CRUD_COMPLETO = [
    "usuario",
    "sector",
    "personal",
    "tipo_personal",
    "tipo_menu",
    "cupo",
    "pedido",
    "entrega",
]
ACCIONES_CRUD = ["index", "show", "new", "update", "destroy"]

# Permisos puntuales que no siguen el CRUD estándar de 5 acciones.
PERMISOS_ADICIONALES = [
    ("rol_index", "Listar roles"),
    ("rol_asignar", "Asignar rol a un usuario"),
    ("usuario_bloquear", "Bloquear o desbloquear un usuario"),
    ("configuracion_show", "Consultar parámetros generales del sistema"),
    ("configuracion_update", "Modificar parámetros generales del sistema"),
    ("pedido_autorizar", "Autorizar o rechazar un pedido"),
    ("pedido_rechazar", "Rechazar un pedido"),
    ("comida_autorizada_index", "Consultar comidas autorizadas"),
    ("resumen_index", "Consultar resúmenes de pedidos, autorizaciones y entregas"),
    ("comida_autorizada_show", "Consultar las comidas autorizadas de una persona"),
]

# Diccionario que asigna a cada rol operativo (no Administrador) la lista de permisos. El Administrador recibe todos los permisos en seed_rol_permisos.
PERMISOS_POR_ROL = {
    "Jefe de Servicio": [
        "pedido_index", "pedido_show", "pedido_new",
        "pedido_update", "pedido_destroy",
        "personal_index", "personal_show", "personal_new",
        "personal_update", "personal_destroy",
        "cupo_index", "cupo_show",
        "tipo_menu_index", "tipo_personal_index",
        "resumen_index",
    ],
    "Servicio de Alimentacion": [
        "pedido_index", "pedido_show", "pedido_autorizar", "pedido_rechazar",
        "cupo_index", "cupo_show", "cupo_new", "cupo_update",
        "personal_index", "personal_show", "personal_new",
        "personal_update", "personal_destroy",
        "sector_index", "sector_show",
        "entrega_index", "entrega_show",
        "comida_autorizada_index",
        "comida_autorizada_show",
        "tipo_menu_index", "tipo_personal_index",
        "resumen_index",
    ],
    "Sector Comedor": [
        "comida_autorizada_index",
        "comida_autorizada_show",
        "entrega_index", "entrega_show", "entrega_new",
        "personal_index", "personal_show",
        "sector_index", "sector_show",
        "cupo_index", "cupo_show",
        "tipo_menu_index", "tipo_personal_index",
        "resumen_index",
    ],
}

# Credenciales del administrador inicial. Deben cambiarse en el primer login;
# se seedean solo para poder acceder por primera vez a la aplicación privada.
ADMIN_EMAIL = "admin@hospital-ludovica.gob.ar"
ADMIN_PASSWORD_INICIAL = "CambiarInmediatamente123"
ADMIN_DNI = "00000000"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_or_create(modelo, defaults=None, **filtros):
    """Busca una fila por ``filtros``; si no existe, la crea con ``defaults``.

    No hace commit: cada función de seed decide cuándo confirmar la
    transacción, de modo que un grupo de inserciones relacionadas quede
    en una sola unidad atómica.
    """
    instancia = modelo.query.filter_by(**filtros).first()
    if instancia is not None:
        return instancia, False
    datos = {**filtros, **(defaults or {})}
    instancia = modelo(**datos)
    db.session.add(instancia)
    db.session.flush()  # asigna id sin cerrar la transacción
    return instancia, True


# ---------------------------------------------------------------------------
# Seeds por módulo
# ---------------------------------------------------------------------------


def seed_tipos_personal():
    """Carga los tipos de personal predefinidos (Residente, Personal Fijo)."""
    for nombre, requiere_sector in TIPOS_PERSONAL:
        _get_or_create(
            StaffType, nombre=nombre, defaults={
                "requiere_sector": requiere_sector}
        )
    db.session.commit()


def seed_tipos_menu():
    """Carga los tipos de menú predefinidos (General, Vegetariano, Celíaco)."""
    for nombre in TIPOS_MENU:
        _get_or_create(MenuType, nombre=nombre)
    db.session.commit()


def seed_tipos_comida():
    """Carga los tipos de comida predefinidos (Desayuno, Almuerzo, Merienda, Cena)."""
    for nombre in TIPOS_COMIDA:
        _get_or_create(FoodType, nombre=nombre)
    db.session.commit()


def seed_estados_pedido():
    """Carga los estados posibles de un pedido (Confirmado, Autorizado, Rechazado)."""
    for nombre in ESTADOS_PEDIDO:
        _get_or_create(RequestState, nombre=nombre)
    db.session.commit()


def seed_condiciones_solicitud():
    """Carga las condiciones de una solicitud (Regular, Excepción)."""
    for nombre in CONDICIONES_SOLICITUD:
        _get_or_create(RequestCondition, nombre=nombre)
    db.session.commit()


def seed_sectores():
    """Carga los sectores/servicios de ejemplo listados en la consigna."""
    for nombre in SECTORES:
        _get_or_create(Sector, nombre=nombre, defaults={"activo": True})
    db.session.commit()


def seed_permisos():
    """Carga los permisos base siguiendo el patrón ``modulo_accion``."""
    for modulo in MODULOS_CON_CRUD_COMPLETO:
        for accion in ACCIONES_CRUD:
            nombre = f"{modulo}_{accion}"
            _get_or_create(
                Permission,
                nombre=nombre,
                defaults={
                    "descripcion": f"Permiso para {accion} sobre {modulo}"},
            )
    for nombre, descripcion in PERMISOS_ADICIONALES:
        _get_or_create(Permission, nombre=nombre, defaults={
                       "descripcion": descripcion})
    db.session.commit()


def seed_roles():
    """Carga los cuatro roles del sistema."""
    for nombre in ROLES:
        _get_or_create(Role, nombre=nombre)
    db.session.commit()


def seed_rol_permisos():
    """Asigna al rol Administrador todos los permisos existentes.

    Los demás roles operativos (Jefe de Servicio, Servicio de Alimentación,
    Sector Comedor) no reciben permisos por defecto en este seed: sus
    permisos puntuales dependen de las reglas de negocio de cada módulo y
    quedan a criterio del equipo asignarlos según se implementen los
    endpoints correspondientes.
    """
    permisos = {p.nombre: p for p in Permission.query.all()}
    roles = {r.nombre: r for r in Role.query.all()}
    admin = Role.query.filter_by(nombre="Administrador").first()
    if admin is None:
        raise RuntimeError(
            "El rol Administrador no existe. Ejecutar seed_roles() antes de "
            "seed_rol_permisos()."
        )
    for permiso in Permission.query.all():
        _get_or_create(RolePermission, rol_id=admin.id, permiso_id=permiso.id)

    for nombre_rol, nombres in PERMISOS_POR_ROL.items():
        rol = roles[nombre_rol]
        for nombre in nombres:
            permiso = permisos.get(nombre)
            if permiso is None:
                raise RuntimeError(f"El permiso '{nombre}' no existe en el catálogo")
            _get_or_create(RolePermission, rol_id=rol.id, permiso_id=permiso.id)

    db.session.commit()


def seed_configuracion():
    """Crea la única fila de ``Configuration`` si todavía no existe.

    A diferencia de ``Configuration.obtener()`` (que solo consulta), este
    seed es el único punto del sistema autorizado a crear y confirmar la
    fila de configuración inicial.
    """
    if Configuration.query.first() is None:
        db.session.add(Configuration())
        db.session.commit()


def seed_usuario_admin():
    """Crea un usuario Administrador inicial para el primer acceso.

    La contraseña queda hasheada, nunca en texto plano. Debe cambiarse
    apenas se realice el primer login; este seed solo garantiza que exista
    una puerta de entrada al sistema recién desplegado.
    """
    rol_admin = Role.query.filter_by(nombre="Administrador").first()
    if rol_admin is None:
        raise RuntimeError(
            "El rol Administrador no existe. Ejecutar seed_roles() antes de "
            "seed_usuario_admin()."
        )
    _get_or_create(
        User,
        email=ADMIN_EMAIL,
        defaults={
            "nombre": "Administrador",
            "apellido": "Sistema",
            "dni": ADMIN_DNI,
            "password": ADMIN_PASSWORD_INICIAL,
            "activo": True,
            "rol_id": rol_admin.id,
            "sector_id": None,
        },
    )
    db.session.commit()


# ---------------------------------------------------------------------------
# Orquestador
# ---------------------------------------------------------------------------


def run_seeds():
    """Ejecuta todos los seeds en el orden correcto según sus dependencias.

    Debe llamarse dentro de un contexto de aplicación Flask activo
    (``app.app_context()``), ya que todas las operaciones usan
    ``db.session``.
    """
    # 1. Catálogos sin dependencias de FK.
    seed_tipos_personal()
    seed_tipos_menu()
    seed_tipos_comida()
    seed_estados_pedido()
    seed_condiciones_solicitud()
    seed_sectores()

    # 2. Permisos y roles (independientes entre sí hasta el paso 3).
    seed_permisos()
    seed_roles()

    # 3. Asociación rol-permiso (depende de 2).
    seed_rol_permisos()

    # 4. Configuración general del sistema.
    seed_configuracion()

    # 5. Usuario administrador inicial (depende del rol Administrador).
    seed_usuario_admin()

    print("Seed completado correctamente.")


if __name__ == "__main__":
    # Ajustar este import según el factory real de la aplicación
    # (por ejemplo: from app import create_app).
    from app import create_app

    app = create_app()
    with app.app_context():
        run_seeds()
