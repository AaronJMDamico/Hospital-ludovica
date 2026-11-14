"""Generación transaccional de almuerzos autorizados para residentes activos."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app.database.models import (
    Authorization,
    AuthorizationDetail,
    FoodType,
    OperationHistory,
    Request,
    RequestDetail,
    RequestState,
    Sector,
    Staff,
    StaffType,
)
from app.database.transaction import transaccion
from app.extensions import db

ZONA_NEGOCIO = ZoneInfo("America/Argentina/Buenos_Aires")
PERMISO_AUTORIZAR = "pedido_autorizar"


class ErrorAlmuerzosResidentes(Exception):
    """Error de reglas de generación con código HTTP y detalles opcionales."""

    def __init__(self, codigo, mensaje, detalles=None):
        """Inicializa el error de generación de almuerzos."""
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def _fechas(inicio, fin):
    """Expande el rango inclusivo recibido a una lista de fechas."""
    return [inicio + timedelta(days=offset) for offset in range((fin - inicio).days + 1)]


def _residentes_activos_bloqueados():
    """Carga residentes activos con menú y bloquea sus filas en orden estable."""
    return db.session.scalars(
        db.select(Staff)
        .join(StaffType, Staff.tipo_personal_id == StaffType.id)
        .where(
            Staff.activo.is_(True),
            Staff.sector_id.is_(None),
            func.lower(StaffType.nombre) == StaffType.RESIDENTE,
        )
        .options(selectinload(Staff.tipo_menu))
        .order_by(Staff.id)
        .with_for_update()
    ).all()


def _omision(residente, fecha, motivo):
    """Arma una omisión con los datos identificatorios y su causa."""
    return {
        "persona": {
            "id": residente.id,
            "dni": residente.dni,
            "nombre": residente.nombre,
            "apellido": residente.apellido,
        },
        "fecha": fecha.isoformat(),
        "motivo": motivo,
    }


def generar_almuerzos(actor, fecha_inicio, fecha_fin, excluir_persona_ids=None):
    """Crea pedidos de almuerzo autorizados para residentes activos.

    Args:
        actor: Usuario autenticado del Servicio de Alimentación.
        fecha_inicio: Primera fecha inclusiva del rango.
        fecha_fin: Última fecha inclusiva del rango.
        excluir_persona_ids: IDs de residentes que se omiten explícitamente.

    Returns:
        Resumen con cantidad de almuerzos, pedidos por fecha y omisiones.

    Raises:
        ErrorAlmuerzosResidentes: Si falta permiso, se solicita una fecha
            anterior a hoy o falta un dato estructural del sistema.
    """
    if actor is None or not actor.has_permission(PERMISO_AUTORIZAR):
        raise ErrorAlmuerzosResidentes(403, "No tenés permiso para realizar esta acción.")

    dias = _fechas(fecha_inicio, fecha_fin)
    hoy = datetime.now(ZONA_NEGOCIO).date()
    anteriores = [fecha.isoformat() for fecha in dias if fecha < hoy]
    if anteriores:
        raise ErrorAlmuerzosResidentes(
            400,
            "No se pueden generar almuerzos para días anteriores.",
            {"fechas": anteriores},
        )

    exclusiones = set(excluir_persona_ids or ())
    omitidos = []
    pedidos_generados = []
    cantidad_generada = 0

    with transaccion():
        # El bloqueo serializa las generaciones concurrentes para este sector.
        sector_residentes = db.session.scalar(
            db.select(Sector)
            .where(func.lower(Sector.nombre) == "residentes")
            .with_for_update()
        )
        if sector_residentes is None or not sector_residentes.activo:
            raise ErrorAlmuerzosResidentes(
                400, 'El sector activo "Residentes" no está configurado.'
            )

        comida = FoodType.por_nombre("Almuerzo")
        estado_autorizado = RequestState.find_by_name("Autorizado")
        if comida is None or estado_autorizado is None:
            raise ErrorAlmuerzosResidentes(
                500, "Falta un dato de catálogo necesario para generar almuerzos."
            )

        residentes = _residentes_activos_bloqueados()
        ids_residentes = {residente.id for residente in residentes}
        ids_invalidos = sorted(exclusiones - ids_residentes)
        if ids_invalidos:
            raise ErrorAlmuerzosResidentes(
                400,
                "Las exclusiones deben corresponder a residentes activos.",
                {"excluir_persona_ids": ids_invalidos},
            )

        pedidos_existentes = db.session.scalars(
            db.select(Request)
            .where(
                Request.sector_id == sector_residentes.id,
                Request.fecha.in_(dias),
            )
            .with_for_update()
        ).all()
        pedido_por_fecha = {pedido.fecha: pedido for pedido in pedidos_existentes}

        detalles_existentes = db.session.execute(
            db.select(RequestDetail.persona_id, Request.fecha)
            .join(Request, Request.id == RequestDetail.pedido_id)
            .where(
                Request.fecha.in_(dias),
                RequestDetail.tipo_comida_id == comida.id,
                RequestDetail.persona_id.in_(ids_residentes or {-1}),
            )
        ).all()
        ya_solicitaron = {
            (persona_id, fecha) for persona_id, fecha in detalles_existentes
        }

        elegibles_por_fecha = {}
        for fecha in dias:
            elegibles = []
            for residente in residentes:
                clave = (residente.id, fecha)
                if residente.id in exclusiones:
                    motivo = "Excluido por solicitud."
                elif clave in ya_solicitaron:
                    motivo = "Ya tiene un almuerzo solicitado para esa fecha."
                else:
                    elegibles.append(residente)
                    continue
                omitidos.append(_omision(residente, fecha, motivo))
            if elegibles:
                elegibles_por_fecha[fecha] = elegibles

        for fecha, elegibles in elegibles_por_fecha.items():
            pedido = pedido_por_fecha.get(fecha)
            if pedido is None:
                pedido = Request.crear(
                    fecha, sector_residentes.id, estado_autorizado.id, actor.id
                )
                pedido_por_fecha[fecha] = pedido
            else:
                pedido.estado_pedido_id = estado_autorizado.id
                pedido.modificado_por_id = actor.id

            autorizacion = pedido.autorizacion
            if autorizacion is None:
                autorizacion = Authorization(
                    pedido_id=pedido.id, usuario_id=actor.id
                )
                db.session.add(autorizacion)
                db.session.flush()

            detalles_autorizados = []
            for residente in elegibles:
                detalle = RequestDetail(
                    pedido_id=pedido.id,
                    persona_id=residente.id,
                    tipo_comida_id=comida.id,
                    tipo_menu_id=residente.tipo_menu_id,
                    condicion_id=None,
                )
                db.session.add(detalle)
                db.session.flush()
                detalles_autorizados.append(AuthorizationDetail(
                    autorizacion_id=autorizacion.id,
                    pedido_detalle_id=detalle.id,
                    autorizada=True,
                ))

            db.session.add_all(detalles_autorizados)
            OperationHistory.registrar(
                usuario_id=actor.id,
                entidad="pedido",
                entidad_id=pedido.id,
                accion="generar_almuerzos_residentes",
                detalle={"fecha": fecha.isoformat(), "cantidad": len(elegibles)},
            )
            pedidos_generados.append({
                "pedido_id": pedido.id,
                "fecha": fecha.isoformat(),
                "cantidad": len(elegibles),
            })
            cantidad_generada += len(elegibles)

    return {
        "generados": cantidad_generada,
        "pedidos_generados": pedidos_generados,
        "total_omitidos": len(omitidos),
        "omitidos": omitidos,
    }
