"""Por cada residente activo y cada fecha del rango se registra un almuerzo ya
autorizado en el pedido del sector Residentes de esa fecha. No consume cupos:
sus solicitudes no tienen condición (ni Regular ni Excepción).
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.database.models import (
    Authorization,
    FoodType,
    Request,
    RequestDetail,
    RequestState,
    Sector,
    Staff,
)
from app.database.transaction import transaccion

COMIDA_ALMUERZO = "Almuerzo"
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
    estado = RequestState.find_by_name(ESTADO_AUTORIZADO)
    if almuerzo is None or estado is None:
        raise RuntimeError("Faltan catálogos de almuerzo en el seed.")
    return almuerzo, estado


def _sector_residentes_bloqueado():
    """Bloquea la fila del sector Residentes; 400 si no existe o está inactivo.

    El bloqueo hace que dos corridas simultáneas no generen duplicados: la
    segunda espera a que termine la primera y después ve sus pedidos.
    """
    sector = Sector.residentes_bloqueado()
    if sector is None or not sector.activo:
        raise ErrorAlmuerzo(
            400,
            "No existe el sector Residentes o está inactivo.",
            {"sector": "Debe existir y estar activo."},
        )
    return sector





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
    almuerzo, estado_autorizado = _catalogos()
    residentes = Staff.residentes_activos()
    ahora = _ahora()
    omitidos = []
    fechas_generadas = []
    generados = 0

    with transaccion():
        sector = _sector_residentes_bloqueado()
        pedidos = Request.por_sector_y_fechas(sector.id, dias)
        existentes = RequestDetail.comidas_asignadas(
            almuerzo.id, dias, [persona.id for persona in residentes],
            ESTADO_RECHAZADO,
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
                pedido = Request.crear(
                    fecha, sector.id, estado_autorizado.id, actor.id)
            elif pedido.estado_pedido.nombre != ESTADO_AUTORIZADO:
                raise ErrorAlmuerzo(
                    409,
                    f"El pedido de residentes del {fecha.isoformat()} no está autorizado.",
                )
            else:
                pedido.fecha_modificacion = ahora

            nuevos = pedido.agregar_detalles([
                {
                    "persona_id": persona.id,
                    "tipo_comida_id": almuerzo.id,
                    "tipo_menu_id": persona.tipo_menu_id,
                    "condicion_id": None,  # sin condición Regular ni Excepción
                }
                for persona in pendientes
            ])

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
