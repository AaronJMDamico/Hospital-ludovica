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
from datetime import date, datetime, time, timedelta

from app.database.models.authorization import Authorization, AuthorizationDetail
from app.database.models.delivery import Delivery, DeliveryDetail
from app.database.models.request import Request, RequestDetail
from app.database.models.staff import Staff
from app.database.models.quota import Quota
from app.utils.business_time import fecha_actual_del_negocio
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
    ("residente", False),
    ("personal fijo", True),
]

TIPOS_MENU = ["general", "vegetariano", "celiaco"]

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
    "Residentes"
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
    ("cupo_index", "Consultar cupos"),
    ("cupo_show", "Consultar un cupo"),
    ("cupo_new", "Crear cupos"),
    ("cupo_update", "Modificar cupos"),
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
# Datos de demostración para los resúmenes
# ---------------------------------------------------------------------------
# Solo para desarrollo: generan 10 pedidos, 10 autorizaciones y 10 entregas
# para poder probar /api/summaries/* y la pantalla de resúmenes.

# Cinco sectores (ya cargados por seed_sectores) con dos personas cada uno.
SECTORES_DEMO = [
    "Quirofano",
    "Laboratorio De Guardia",
    "Hemoterapia",
    "Rayos",
    "Esterilizacion",
]

PERSONAL_DEMO = [
    # (sector, dni, nombre, apellido, tipo de menú)
    ("Quirofano", "90000001", "Lucia", "Fernandez", "general"),
    ("Quirofano", "90000002", "Martin", "Gomez", "vegetariano"),
    ("Laboratorio De Guardia", "90000003", "Sofia", "Ramirez", "general"),
    ("Laboratorio De Guardia", "90000004", "Diego", "Acosta", "celiaco"),
    ("Hemoterapia", "90000005", "Carla", "Benitez", "vegetariano"),
    ("Hemoterapia", "90000006", "Pablo", "Sosa", "general"),
    ("Rayos", "90000007", "Valeria", "Molina", "general"),
    ("Rayos", "90000008", "Nicolas", "Ibarra", "celiaco"),
    ("Esterilizacion", "90000009", "Julieta", "Rios", "vegetariano"),
    ("Esterilizacion", "90000010", "Gaston", "Paz", "general"),
]

# Usuarios operativos de prueba para iniciar sesión en el portal (misma clave que admin).
USUARIOS_PORTAL_DEMO = [
    # (email, nombre, apellido, dni, rol, sector_nombre_o_None)
    (
        "jefe.quirofano@hospital-ludovica.gob.ar",
        "Roberto",
        "Salazar",
        "80000001",
        "Jefe de Servicio",
        "Quirofano",
    ),
    (
        "jefe.laboratorio@hospital-ludovica.gob.ar",
        "Elena",
        "Duarte",
        "80000002",
        "Jefe de Servicio",
        "Laboratorio De Guardia",
    ),
    (
        "alimentacion@hospital-ludovica.gob.ar",
        "Marta",
        "Villalba",
        "80000003",
        "Servicio de Alimentacion",
        None,
    ),
    (
        "comedor@hospital-ludovica.gob.ar",
        "Carlos",
        "Peralta",
        "80000004",
        "Sector Comedor",
        None,
    ),
]

# Residentes activos (sin sector fijo) para probar /almuerzos-residentes.
RESIDENTES_DEMO = [
    # (dni, nombre, apellido, tipo de menú)
    ("90000011", "Agustina", "Ledesma", "general"),
    ("90000012", "Franco", "Herrera", "vegetariano"),
    ("90000013", "Camila", "Vega", "celiaco"),
]

# Cupos por sector y comida para probar cálculo Regular/Excepción y reporte de desvíos.
CUPOS_DEMO = [
    # (sector, comida, cantidad)
    ("Quirofano", "Desayuno", 2),
    ("Quirofano", "Almuerzo", 1),
    ("Quirofano", "Merienda", 2),
    ("Quirofano", "Cena", 1),
    ("Laboratorio De Guardia", "Desayuno", 1),
    ("Laboratorio De Guardia", "Almuerzo", 2),
    ("Laboratorio De Guardia", "Merienda", 1),
    ("Laboratorio De Guardia", "Cena", 1),
    ("Hemoterapia", "Almuerzo", 2),
    ("Hemoterapia", "Cena", 2),
    ("Rayos", "Desayuno", 2),
    ("Rayos", "Almuerzo", 1),
    ("Esterilizacion", "Almuerzo", 2),
    ("Esterilizacion", "Cena", 1),
]

# Cada sector pide dos días: uno en septiembre y otro en octubre (así se
# prueba agrupar por mes y por semana). Los sectores se desfasan un día.
FECHAS_BASE = (date(2026, 9, 21), date(2026, 10, 5))

# Comidas que se piden en cada uno de los dos días de cada sector.
COMIDAS_POR_DIA = (("Almuerzo", "Cena"), ("Desayuno", "Almuerzo"))

# Los pedidos se numeran 0..9 (sector * 2 + día). Estos casos hacen que las
# diferencias de los resúmenes no sean todas cero:
PEDIDOS_RECHAZADOS = {4, 9}   # ninguna comida autorizada
PEDIDOS_PARCIALES = {1, 6}    # se autoriza todo menos la última comida
MOTIVO_RECHAZO_DEMO = "Excede el cupo disponible del sector."
ENTREGAS_DEMO = 10            # cantidad de operaciones de entrega a crear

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


def _get_or_create_tipo(modelo, nombre, defaults=None):
    """Busca o crea un tipo de catálogo con nombre canónico en minúsculas.

    Si encuentra un registro anterior con distinta capitalización, lo
    normaliza para mantener la misma representación en la base.

    Args:
        modelo: Modelo ``MenuType`` o ``StaffType``.
        nombre: Nombre canónico del tipo.
        defaults: Valores adicionales para una nueva fila.

    Returns:
        Tupla con el registro encontrado o creado y un booleano que indica
        si se creó.
    """
    nombre = nombre.strip().lower()
    instancia = db.session.scalar(db.select(modelo).where(
        db.func.lower(modelo.nombre) == nombre))
    if instancia is not None:
        instancia.nombre = nombre
        return instancia, False
    instancia = modelo(nombre=nombre, **(defaults or {}))
    db.session.add(instancia)
    db.session.flush()
    return instancia, True


# ---------------------------------------------------------------------------
# Seeds por módulo
# ---------------------------------------------------------------------------


def seed_tipos_personal():
    """Carga los tipos de personal predefinidos (Residente, Personal Fijo)."""
    for nombre, requiere_sector in TIPOS_PERSONAL:
        _get_or_create_tipo(
            StaffType, nombre, defaults={"requiere_sector": requiere_sector}
        )
    db.session.commit()


def seed_tipos_menu():
    """Carga los tipos de menú predefinidos (General, Vegetariano, Celíaco)."""
    for nombre in TIPOS_MENU:
        _get_or_create_tipo(MenuType, nombre)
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
    """Carga los permisos base y elimina el permiso obsoleto cupo_destroy."""
    permisos_obsoletos = Permission.query.filter(
        Permission.nombre.in_(("cupo_destroy",))
    ).all()
    for permiso in permisos_obsoletos:
        db.session.delete(permiso)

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
    admin = Role.find_by_name("Administrador")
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
    """Crea la configuración inicial sin sobrescribir valores existentes.

    A diferencia de ``Configuration.obtener()`` (que solo consulta), este
    seed es el único punto del sistema autorizado a crear y confirmar la
    fila de configuración inicial. Los defaults se aplican únicamente al
    crearla, por lo que los cambios del Administrador se conservan.

    Returns:
        None.
    """
    configuracion = Configuration.obtener()
    _get_or_create(
        Configuration,
        id=configuracion.id if configuracion is not None else 1,
        defaults={
            "horario_desayuno_inicio": time(7, 0),
            "horario_desayuno_fin": time(10, 0),
            "horario_almuerzo_inicio": time(12, 0),
            "horario_almuerzo_fin": time(15, 0),
            "horario_merienda_inicio": time(15, 0),
            "horario_merienda_fin": time(18, 0),
            "horario_cena_inicio": time(19, 0),
            "horario_cena_fin": time(22, 0),
            "horario_corte": time(18, 0),
        },
    )
    db.session.commit()


def seed_usuario_admin():
    """Crea un usuario Administrador inicial para el primer acceso.

    La contraseña queda hasheada, nunca en texto plano. Debe cambiarse
    apenas se realice el primer login; este seed solo garantiza que exista
    una puerta de entrada al sistema recién desplegado.
    """
    rol_admin = Role.find_by_name("Administrador")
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

def seed_datos_demo():
    """Carga personal, pedidos, autorizaciones y entregas de demostración.

    Resultado: 10 pedidos (40 comidas solicitadas), 10 autorizaciones y 10
    entregas, repartidos en 5 sectores y 2 meses. Totales esperados en los
    resúmenes: 40 pedidas, 30 autorizadas y 10 entregadas.

    Es idempotente: cada fila se busca por su clave natural (sector+fecha,
    pedido+comida+persona, pedido, detalle autorizado, responsable+hora)
    antes de crearse. Todo se atribuye al usuario Administrador para no
    depender de otros usuarios. Requiere que ya existan los catálogos,
    sectores y el usuario Administrador.
    """
    admin = User.query.filter_by(email=ADMIN_EMAIL).first()
    tipo_fijo = StaffType.query.filter_by(nombre="personal fijo").first()
    if admin is None or tipo_fijo is None:
        raise RuntimeError(
            "Faltan el usuario Administrador o los catálogos. Ejecutar el "
            "resto de los seeds antes de seed_datos_demo()."
        )

    sectores = {s.nombre: s for s in Sector.query.all()}
    menus = {m.nombre.lower(): m for m in MenuType.query.all()}
    comidas = {c.nombre: c for c in FoodType.query.all()}
    estados = {e.nombre: e for e in RequestState.query.all()}
    condiciones = {c.nombre: c for c in RequestCondition.query.all()}

    # 1) Personal: es quien figura en cada solicitud nominada.
    personal = {nombre: [] for nombre in SECTORES_DEMO}
    for sector, dni, nombre, apellido, menu in PERSONAL_DEMO:
        persona, _ = _get_or_create(
            Staff,
            dni=dni,
            defaults={
                "nombre": nombre,
                "apellido": apellido,
                "activo": True,
                "tipo_personal_id": tipo_fijo.id,
                "tipo_menu_id": menus[menu].id,
                "sector_id": sectores[sector].id,
            },
        )
        personal[sector].append(persona)

    # 2) Pedidos, sus solicitudes y la resolución de cada uno.
    # ``candidatas`` guarda los almuerzos autorizados, que son los que luego
    # se entregan: el resto queda "autorizado y no entregado" a propósito,
    # para que el resumen de entregas muestre una diferencia.
    candidatas = []
    for i, sector in enumerate(SECTORES_DEMO):
        for dia in (0, 1):
            n = i * 2 + dia
            fecha = FECHAS_BASE[dia] + timedelta(days=i)
            rechazado = n in PEDIDOS_RECHAZADOS

            pedido, _ = _get_or_create(
                Request,
                sector_id=sectores[sector].id,
                fecha=fecha,
                defaults={
                    "estado_pedido_id": estados[
                        "Rechazado" if rechazado else "Autorizado"].id,
                    "creado_por_id": admin.id,
                },
            )

            # Solicitudes: cada persona pide las comidas del día. La segunda
            # persona del segundo día se marca como "Excepcion".
            solicitudes = []
            for orden, persona in enumerate(personal[sector]):
                for comida in COMIDAS_POR_DIA[dia]:
                    condicion = "Excepcion" if (dia == 1 and orden == 1) else "Regular"
                    detalle, _ = _get_or_create(
                        RequestDetail,
                        pedido_id=pedido.id,
                        tipo_comida_id=comidas[comida].id,
                        persona_id=persona.id,
                        defaults={
                            "tipo_menu_id": persona.tipo_menu_id,
                            "condicion_id": condiciones[condicion].id,
                        },
                    )
                    solicitudes.append((persona, comida, detalle))

            # Autorización: se resuelve el día anterior a la comida.
            autorizacion, _ = _get_or_create(
                Authorization,
                pedido_id=pedido.id,
                defaults={
                    "usuario_id": admin.id,
                    "fecha_hora": datetime.combine(
                        fecha - timedelta(days=1), time(15, 0)),
                    "motivo_rechazo": MOTIVO_RECHAZO_DEMO if rechazado else None,
                },
            )

            almuerzos = {}
            for pos, (persona, comida, detalle) in enumerate(solicitudes):
                es_ultima = pos == len(solicitudes) - 1
                autorizada = not rechazado and not (
                    n in PEDIDOS_PARCIALES and es_ultima)
                aut_detalle, _ = _get_or_create(
                    AuthorizationDetail,
                    autorizacion_id=autorizacion.id,
                    pedido_detalle_id=detalle.id,
                    defaults={"autorizada": autorizada},
                )
                if autorizada and comida == "Almuerzo":
                    almuerzos[persona.id] = aut_detalle

            for persona in personal[sector]:
                if persona.id in almuerzos:
                    candidatas.append((fecha, persona, almuerzos[persona.id]))

    # 3) Entregas: una operación por persona que retira su almuerzo.
    for fecha, persona, aut_detalle in candidatas[:ENTREGAS_DEMO]:
        entrega, _ = _get_or_create(
            Delivery,
            responsable_id=persona.id,
            fecha_hora=datetime.combine(fecha, time(12, 30)),
            defaults={"usuario_id": admin.id},
        )
        _get_or_create(
            DeliveryDetail,
            autorizacion_detalle_id=aut_detalle.id,
            defaults={
                "entrega_id": entrega.id,
                "tipo_menu_id": persona.tipo_menu_id,
            },
        )

    # 4) Usuarios operativos del portal para probar los 3 roles.
    roles = {r.nombre: r for r in Role.query.all()}
    for email, nombre, apellido, dni, nombre_rol, nombre_sector in USUARIOS_PORTAL_DEMO:
        _get_or_create(
            User,
            email=email,
            defaults={
                "nombre": nombre,
                "apellido": apellido,
                "dni": dni,
                "password": ADMIN_PASSWORD_INICIAL,
                "activo": True,
                "rol_id": roles[nombre_rol].id,
                "sector_id": sectores[nombre_sector].id if nombre_sector else None,
            },
        )

    # 5) Personal residente para probar la generación de almuerzos de residentes.
    tipo_residente = StaffType.query.filter_by(nombre="residente").first()
    if tipo_residente is not None:
        for dni, nombre, apellido, menu in RESIDENTES_DEMO:
            _get_or_create(
                Staff,
                dni=dni,
                defaults={
                    "nombre": nombre,
                    "apellido": apellido,
                    "activo": True,
                    "tipo_personal_id": tipo_residente.id,
                    "tipo_menu_id": menus[menu].id,
                    "sector_id": None,
                },
            )

    # 6) Cupos iniciales por sector y tipo de comida.
    for nombre_sector, nombre_comida, cantidad in CUPOS_DEMO:
        _get_or_create(
            Quota,
            sector_id=sectores[nombre_sector].id,
            tipo_comida_id=comidas[nombre_comida].id,
            defaults={"cantidad": cantidad},
        )

    # 7) Pedidos operativos actuales (hoy y mañana) para probar Kiosco, Edición y Autorizaciones.
    hoy = fecha_actual_del_negocio()
    maniana = hoy + timedelta(days=1)

    # 7.a) Pedidos AUTORIZADOS para HOY en Quirofano y Laboratorio (listos para entregar en Kiosco).
    for nombre_sector in ("Quirofano", "Laboratorio De Guardia"):
        pedido_hoy, _ = _get_or_create(
            Request,
            sector_id=sectores[nombre_sector].id,
            fecha=hoy,
            defaults={
                "estado_pedido_id": estados["Autorizado"].id,
                "creado_por_id": admin.id,
            },
        )
        if pedido_hoy.estado_pedido_id == estados["Confirmado"].id:
            pedido_hoy.estado_pedido_id = estados["Autorizado"].id

        aut_hoy, _ = _get_or_create(
            Authorization,
            pedido_id=pedido_hoy.id,
            defaults={
                "usuario_id": admin.id,
                "fecha_hora": datetime.combine(hoy - timedelta(days=1), time(16, 0)),
                "motivo_rechazo": None,
            },
        )
        for orden, persona in enumerate(personal[nombre_sector]):
            for nombre_comida in TIPOS_COMIDA:
                condicion = "Excepcion" if orden == 1 and nombre_comida == "Almuerzo" else "Regular"
                det_hoy, _ = _get_or_create(
                    RequestDetail,
                    pedido_id=pedido_hoy.id,
                    tipo_comida_id=comidas[nombre_comida].id,
                    persona_id=persona.id,
                    defaults={
                        "tipo_menu_id": persona.tipo_menu_id,
                        "condicion_id": condiciones[condicion].id,
                    },
                )
                aut_det_hoy, _ = _get_or_create(
                    AuthorizationDetail,
                    autorizacion_id=aut_hoy.id,
                    pedido_detalle_id=det_hoy.id,
                    defaults={"autorizada": True},
                )
                # Registra 1 entrega hoy (Desayuno de la primera persona de Quirofano).
                if nombre_sector == "Quirofano" and orden == 0 and nombre_comida == "Desayuno":
                    entrega_hoy, _ = _get_or_create(
                        Delivery,
                        responsable_id=persona.id,
                        fecha_hora=datetime.combine(hoy, time(8, 15)),
                        defaults={"usuario_id": admin.id},
                    )
                    _get_or_create(
                        DeliveryDetail,
                        autorizacion_detalle_id=aut_det_hoy.id,
                        defaults={
                            "entrega_id": entrega_hoy.id,
                            "tipo_menu_id": persona.tipo_menu_id,
                        },
                    )

    # 7.b) Pedidos CONFIRMADOS (pendientes) para MAÑANA en Quirofano y Laboratorio
    # (listos para editar/eliminar como Jefe o autorizar/rechazar como Alimentación).
    for nombre_sector in ("Quirofano", "Laboratorio De Guardia"):
        pedido_maniana, creado = _get_or_create(
            Request,
            sector_id=sectores[nombre_sector].id,
            fecha=maniana,
            defaults={
                "estado_pedido_id": estados["Confirmado"].id,
                "creado_por_id": admin.id,
            },
        )
        if creado:
            for orden, persona in enumerate(personal[nombre_sector]):
                for nombre_comida in ("Desayuno", "Almuerzo", "Cena"):
                    condicion = "Excepcion" if orden == 1 and nombre_comida == "Almuerzo" else "Regular"
                    _get_or_create(
                        RequestDetail,
                        pedido_id=pedido_maniana.id,
                        tipo_comida_id=comidas[nombre_comida].id,
                        persona_id=persona.id,
                        defaults={
                            "tipo_menu_id": persona.tipo_menu_id,
                            "condicion_id": condiciones[condicion].id,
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

    # 6. Datos de demostración para los resúmenes (dependen de todo lo anterior).
    seed_datos_demo()

    print("Seed completado correctamente.")


if __name__ == "__main__":
    # Ajustar este import según el factory real de la aplicación
    # (por ejemplo: from app import create_app).
    from app import create_app

    app = create_app()
    with app.app_context():
        run_seeds()
