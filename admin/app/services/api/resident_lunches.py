"""Generación de almuerzos de residentes (Servicio de Alimentación).

Por cada residente activo y cada fecha del rango se registra un almuerzo ya
autorizado en el pedido del sector Residentes de esa fecha. No consume cupos:
sus solicitudes quedan como Excepción, igual que cualquier comida sin cupo.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError

from app.database.models import (
    Authorization,
    FoodType,
    Request,
    RequestCondition,
    RequestDetail,
    RequestState,
    Sector,
    Staff,
    StaffType,
)
from app.database.transaction import transaccion
from app.extensions import db

SECTOR_RESIDENTES = "Residentes"
COMIDA_ALMUERZO = "Almuerzo"
CONDICION_EXCEPCION = "Excepcion"
ESTADO_AUTORIZADO = "Autorizado"
ESTADO_RECHAZADO = "Rechazado"
ZONA_NEGOCIO = ZoneInfo("America/Argentina/Buenos_Aires")
MOTIVO_EXCLUIDA = "Excluida por la solicitud."


class ErrorAlmuerzo(Exception):
    """Error de negocio de almuerzos con código HTTP y detalles de respuesta."""

    def __init__(self, codigo, mensaje, detalles=None):
        """Inicializa el error con código HTTP, mensaje y detalles opcionales."""
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def _hoy():
    """Fecha actual en la zona de negocio."""
    return datetime.now(ZONA_NEGOCIO).date()


def _ahora():
    """Momento actual en UTC sin zona, como se guarda en la base."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _catalogos():
    """Devuelve los catálogos necesarios; si falta alguno, el seed está incompleto."""
    almuerzo = FoodType.por_nombre(COMIDA_ALMUERZO)
    condicion = RequestCondition.find_by_name(CONDICION_EXCEPCION)
    estado = RequestState.find_by_name(ESTADO_AUTORIZADO)
    if almuerzo is None or condicion is None or estado is None:
        raise RuntimeError("Faltan catálogos de almuerzo en el seed.")
    return almuerzo, condicion, estado


def _sector_residentes_bloqueado():
    """Bloquea la fila del sector Residentes; 400 si no existe o está inactivo.

    El bloqueo hace que dos corridas simultáneas no generen duplicados: la
    segunda espera a que termine la primera y después ve sus pedidos.
    """
    sector = db.session.scalar(
        db.select(Sector)
        .where(Sector.nombre == SECTOR_RESIDENTES)
        .with_for_update()
    )
    if sector is None or not sector.activo:
        raise ErrorAlmuerzo(
            400,
            "No existe el sector Residentes o está inactivo.",
            {"sector": "Debe existir y estar activo."},
        )
    return sector


def _residentes_activos():
    """Personal activo de tipo Residente, sin sector asignado."""
    return db.session.scalars(
        db.select(Staff)
        .where(
            Staff.activo.is_(True),
            Staff.sector_id.is_(None),
            Staff.tipo_personal.has(nombre=StaffType.RESIDENTE),
        )
        .order_by(Staff.apellido, Staff.nombre, Staff.id)
    ).all()


def _almuerzos_existentes(almuerzo_id, fechas, persona_ids):
    """Devuelve ``{(persona_id, fecha): nombre_del_sector}`` de los almuerzos ya asignados.

    Cuenta todos los pedidos que no estén Rechazados, también los del sector
    Residentes. Así una corrida repetida omite lo que ya se generó.
    """
    if not persona_ids:
        return {}
    filas = db.session.execute(
        db.select(RequestDetail.persona_id, Request.fecha, Sector.nombre)
        .join(Request, RequestDetail.pedido_id == Request.id)
        .join(Sector, Request.sector_id == Sector.id)
        .join(RequestState, Request.estado_pedido_id == RequestState.id)
        .where(
            RequestDetail.tipo_comida_id == almuerzo_id,
            RequestDetail.persona_id.in_(persona_ids),
            Request.fecha.in_(fechas),
            RequestState.nombre != ESTADO_RECHAZADO,
        )
    ).all()
    return {(persona_id, fecha): sector for persona_id, fecha, sector in filas}


def generar(actor, fecha_inicio, fecha_fin, excluir_ids):
    """Genera los almuerzos de residentes para el rango. Devuelve el resultado.

    El resultado trae la cantidad generada, las fechas con pedido nuevo o
    ampliado y la lista de omitidos con su motivo.
    """
    if fecha_inicio < _hoy():
        raise ErrorAlmuerzo(
            400,
            "No se pueden generar almuerzos para fechas pasadas.",
            {"fecha_inicio": "La fecha es anterior a hoy."},
        )

    dias = [
        fecha_inicio + timedelta(days=offset)
        for offset in range((fecha_fin - fecha_inicio).days + 1)
    ]
    almuerzo, condicion, estado_autorizado = _catalogos()
    residentes = _residentes_activos()
    ahora = _ahora()
    omitidos = []
    fechas_generadas = []
    generados = 0

    with transaccion():
        sector = _sector_residentes_bloqueado()
        pedidos = {
            pedido.fecha: pedido
            for pedido in db.session.scalars(
                db.select(Request).where(
                    Request.sector_id == sector.id,
                    Request.fecha.in_(dias),
                )
            ).all()
        }
        existentes = _almuerzos_existentes(
            almuerzo.id, dias, [persona.id for persona in residentes]
        )

        for fecha in dias:
            pendientes = []
            for persona in residentes:
                if persona.id in excluir_ids:
                    omitidos.append({
                        "person_id": persona.id,
                        "fecha": fecha.isoformat(),
                        "motivo": MOTIVO_EXCLUIDA,
                    })
                elif (persona.id, fecha) in existentes:
                    omitidos.append({
                        "person_id": persona.id,
                        "fecha": fecha.isoformat(),
                        "motivo": (
                            "Ya tiene el almuerzo asignado en el pedido "
                            f"del sector {existentes[(persona.id, fecha)]}."
                        ),
                    })
                else:
                    pendientes.append(persona)

            if not pendientes:
                continue

            pedido = pedidos.get(fecha)
            if pedido is None:
                pedido = Request.crear(fecha, sector.id, estado_autorizado.id, actor.id)
            elif pedido.estado_pedido.nombre != ESTADO_AUTORIZADO:
                raise ErrorAlmuerzo(
                    409,
                    f"El pedido de residentes del {fecha.isoformat()} no está autorizado.",
                )
            else:
                pedido.fecha_modificacion = ahora

            nuevos = []
            for persona in pendientes:
                detalle = RequestDetail(
                    persona_id=persona.id,
                    tipo_comida_id=almuerzo.id,
                    tipo_menu_id=persona.tipo_menu_id,
                    condicion_id=condicion.id,
                )
                pedido.detalles.append(detalle)
                nuevos.append(detalle)
            db.session.flush()

            Authorization.agregar_autorizadas(
                pedido, actor.id, [d.id for d in nuevos], ahora
            )
            generados += len(nuevos)
            fechas_generadas.append(fecha.isoformat())

    return {
        "generados": generados,
        "fechas": fechas_generadas,
        "omitidos": omitidos,
    }