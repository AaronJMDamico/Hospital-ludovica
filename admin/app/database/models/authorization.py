"""Modelos de autorización de pedidos y su detalle nominado."""
from datetime import datetime, timezone

from sqlalchemy.orm import selectinload

from app.extensions import db

ESTADO_AUTORIZADO = "Autorizado"
ESTADO_CONFIRMADO = "Confirmado"


class Authorization(db.Model):
    """Resolución (autorización o rechazo) de un pedido por Alimentación.

    Cada pedido tiene a lo sumo una autorización (``pedido_id`` es único).
    Registra quién resolvió (``usuario``), cuándo (``fecha_hora``) y, si fue
    un rechazo, el ``motivo_rechazo``. El resultado por cada solicitud
    nominada se guarda en ``AuthorizationDetail``.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "autorizacion"

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedido.id"), unique=True, nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    fecha_hora = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    motivo_rechazo = db.Column(db.String(255), nullable=True)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    pedido = db.relationship("Request", back_populates="autorizacion")
    usuario = db.relationship("User", back_populates="autorizaciones")

    detalles = db.relationship(
        "AuthorizationDetail",
        back_populates="autorizacion",
        cascade="all, delete-orphan",
    )

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self):
        """Representación legible de la autorización para depuración."""
        return f"<Autorizacion pedido_id={self.pedido_id}>"

    # ------------------------------------------------------------------
    # Búsquedas por clave
    # ------------------------------------------------------------------

    @classmethod
    def por_pedido_id(cls, pedido_id: int):
        """Devuelve la autorización asociada al pedido, o None."""
        return db.session.scalar(db.select(cls).where(cls.pedido_id == pedido_id))

    # ------------------------------------------------------------------
    # Persistencia
    # ------------------------------------------------------------------

    @classmethod
    def registrar_autorizacion(cls, pedido, actor_id: int, decisiones: dict,
                               estado_autorizado_id: int) -> "Authorization":
        """Guarda la autorización con sus detalles, actualiza el pedido y audita."""
        from app.database.models.history import OperationHistory

        try:
            autorizacion = cls(pedido_id=pedido.id, usuario_id=actor_id)
            db.session.add(autorizacion)
            db.session.flush()
            for detalle_id, autorizada in decisiones.items():
                db.session.add(AuthorizationDetail(
                    autorizacion_id=autorizacion.id,
                    pedido_detalle_id=detalle_id,
                    autorizada=autorizada,
                ))
            pedido.estado_pedido_id = estado_autorizado_id
            cantidad = sum(1 for valor in decisiones.values() if valor)
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="pedido",
                entidad_id=pedido.id,
                accion="autorizar",
                detalle={
                    "autorizadas": cantidad,
                    "no_autorizadas": len(decisiones) - cantidad,
                },
            )
            db.session.commit()
            return autorizacion
        except Exception:
            db.session.rollback()
            raise

    @classmethod
    def registrar_rechazo(cls, pedido, actor_id: int, motivo: str | None,
                          estado_rechazado_id: int) -> "Authorization":
        """Guarda el rechazo del pedido, actualiza su estado y audita."""
        from app.database.models.history import OperationHistory

        try:
            autorizacion = cls(
                pedido_id=pedido.id,
                usuario_id=actor_id,
                motivo_rechazo=motivo,
            )
            db.session.add(autorizacion)
            pedido.estado_pedido_id = estado_rechazado_id
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="pedido",
                entidad_id=pedido.id,
                accion="rechazar",
                detalle={"motivo": motivo},
            )
            db.session.commit()
            return autorizacion
        except Exception:
            db.session.rollback()
            raise

    # ------------------------------------------------------------------
    # Correcciones de una autorización existente
    # ------------------------------------------------------------------

    def corregir(self, pedido, actor_id: int, decisiones: dict, ahora) -> list[dict]:
        """Aplica nuevas decisiones sobre una autorización ya registrada.

        Solo cambia las solicitudes cuyo valor es distinto. Las cantidades
        pedidas (``RequestDetail``) no se tocan. Por cada solicitud modificada
        queda un registro de auditoría (usuario y fecha/hora de ``OperationHistory``,
        más valor anterior y nuevo). Si hubo cambios, quien corrige pasa a ser
        el responsable de la autorización y se actualiza la versión del pedido.

        Returns:
            Lista de cambios ``{"detalle_id", "anterior", "nuevo"}``.
        """
        from app.database.models.history import OperationHistory

        try:
            por_detalle = {fila.pedido_detalle_id: fila for fila in self.detalles}
            cambios = []
            for detalle_id, nueva in decisiones.items():
                fila = por_detalle[detalle_id]
                if fila.autorizada == nueva:
                    continue
                anterior = fila.autorizada
                fila.autorizada = nueva
                cambios.append(
                    {"detalle_id": detalle_id, "anterior": anterior, "nuevo": nueva}
                )
                OperationHistory.registrar(
                    usuario_id=actor_id,
                    entidad="solicitud",
                    entidad_id=detalle_id,
                    accion="corregir_autorizacion",
                    detalle={"pedido_id": pedido.id,
                             "anterior": anterior, "nuevo": nueva},
                )
            if cambios:
                self.usuario_id = actor_id
                self.fecha_hora = ahora
                # Se fija explícitamente: el cambio es en las solicitudes y el
                # onupdate de Request no se dispara si no cambia la fila del pedido.
                pedido.fecha_modificacion = ahora
            db.session.commit()
            return cambios
        except Exception:
            db.session.rollback()
            raise

    def revocar_y_rechazar(self, pedido, actor_id: int, motivo: str,
                           estado_rechazado_id: int, ahora) -> None:
        """Deja sin efecto una autorización y rechaza el pedido, en una transacción.

        Pasa a no autorizadas las solicitudes que estaban autorizadas (cada una
        queda en auditoría), guarda el motivo y cambia el pedido a Rechazado.
        """
        from app.database.models.history import OperationHistory

        try:
            for fila in self.detalles:
                if not fila.autorizada:
                    continue
                fila.autorizada = False
                OperationHistory.registrar(
                    usuario_id=actor_id,
                    entidad="solicitud",
                    entidad_id=fila.pedido_detalle_id,
                    accion="corregir_autorizacion",
                    detalle={"pedido_id": pedido.id,
                             "anterior": True, "nuevo": False},
                )
            self.usuario_id = actor_id
            self.fecha_hora = ahora
            self.motivo_rechazo = motivo
            pedido.estado_pedido_id = estado_rechazado_id
            pedido.fecha_modificacion = ahora
            OperationHistory.registrar(
                usuario_id=actor_id,
                entidad="pedido",
                entidad_id=pedido.id,
                accion="rechazar",
                detalle={"motivo": motivo, "estado_anterior": "Autorizado"},
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

    @classmethod
    def agregar_autorizadas(cls, pedido, actor_id: int, detalle_ids: list,
                            ahora) -> None:
        """Agrega solicitudes ya autorizadas a un pedido, sin confirmar la transacción.

        Si el pedido todavía no tiene autorización, la crea con quien opera y la
        fecha y hora actuales. Si ya la tiene, solo agrega las solicitudes indicadas.
        Deja un registro de auditoría con las solicitudes agregadas.
        """
        from app.database.models.history import OperationHistory

        autorizacion = cls.por_pedido_id(pedido.id)
        if autorizacion is None:
            autorizacion = cls(
                pedido_id=pedido.id,
                usuario_id=actor_id,
                fecha_hora=ahora,
            )
            db.session.add(autorizacion)
            db.session.flush()

        for detalle_id in detalle_ids:
            db.session.add(AuthorizationDetail(
                autorizacion_id=autorizacion.id,
                pedido_detalle_id=detalle_id,
                autorizada=True,
            ))
        db.session.flush()

        OperationHistory.registrar(
            usuario_id=actor_id,
            entidad="pedido",
            entidad_id=pedido.id,
            accion="generar_almuerzos_residentes",
            detalle={"fecha": pedido.fecha.isoformat(),
                     "solicitudes": detalle_ids},
        )

class AuthorizationDetail(db.Model):
    """Autorización o no autorización de una solicitud nominada puntual.

    Cada detalle se vincula con un único ``RequestDetail`` (``pedido_detalle_id``
    es único) y, si la comida autorizada fue retirada, con un
    ``DeliveryDetail`` en ``entrega_detalle``.
    """

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "autorizacion_detalle"

    id = db.Column(db.Integer, primary_key=True)
    autorizacion_id = db.Column(db.Integer, db.ForeignKey("autorizacion.id"), nullable=False)
    pedido_detalle_id = db.Column(db.Integer, db.ForeignKey("pedido_detalle.id"), unique=True, nullable=False)
    autorizada = db.Column(db.Boolean, nullable=False, default=False)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    autorizacion = db.relationship("Authorization", back_populates="detalles")
    pedido_detalle = db.relationship("RequestDetail", back_populates="autorizacion_detalle")

    entrega_detalle = db.relationship("DeliveryDetail", back_populates="autorizacion_detalle", uselist=False)

    # ------------------------------------------------------------------
    # Búsquedas por clave
    # ------------------------------------------------------------------

    @classmethod
    def por_pedido_detalle(cls, detalle_id: int):
        """Devuelve el detalle de autorización por pedido_detalle, o None."""
        return db.session.scalar(
            db.select(cls).where(cls.pedido_detalle_id == detalle_id))

    # ------------------------------------------------------------------
    # Totales
    # ------------------------------------------------------------------

    @classmethod
    def calcular_totales(cls, pedido):
        """Calcula totales pedidos y autorizados a partir de las solicitudes.

        Las autorizadas son None mientras el pedido está pendiente; un
        pedido rechazado tiene 0.

        Args:
            pedido: Pedido (``Request``) cuyas solicitudes se totalizan.

        Returns:
            Diccionario con las claves ``pedidas``, ``autorizadas`` y
            ``por_comida_menu`` (lista con el desglose por tipo de comida
            y de menú).
        """
        pendiente = pedido.estado_pedido.nombre == ESTADO_CONFIRMADO
        grupos = {}
        for detalle in pedido.detalles:
            clave = (detalle.tipo_comida.nombre, detalle.tipo_menu.nombre)
            grupo = grupos.setdefault(clave, {"pedidas": 0, "autorizadas": 0})
            grupo["pedidas"] += 1
            aut = detalle.autorizacion_detalle
            if aut is not None and aut.autorizada:
                grupo["autorizadas"] += 1
        por_comida_menu = [
            {
                "tipo_comida": comida,
                "tipo_menu": menu,
                "pedidas": datos["pedidas"],
                "autorizadas": None if pendiente else datos["autorizadas"],
            }
            for (comida, menu), datos in sorted(grupos.items())
        ]
        return {
            "pedidas": sum(g["pedidas"] for g in grupos.values()),
            "autorizadas": None if pendiente else sum(
                g["autorizadas"] for g in grupos.values()
            ),
            "por_comida_menu": por_comida_menu,
        }

    # ------------------------------------------------------------------
    # Listados y consultas de comidas autorizadas
    # ------------------------------------------------------------------

    @staticmethod
    def _like(columna, texto):
        """Búsqueda parcial escapando comodines."""
        seguro = texto.replace("\\", "\\\\").replace(
            "%", r"\%").replace("_", r"\_")
        return columna.ilike(f"%{seguro}%", escape="\\")

    @classmethod
    def _comidas_base(cls):
        """Select de solicitudes autorizadas de pedidos en estado Autorizado."""
        from app.database.models.catalogues import RequestState
        from app.database.models.request import Request, RequestDetail
        from app.database.models.staff import Staff

        return (
            db.select(cls)
            .join(RequestDetail, cls.pedido_detalle_id == RequestDetail.id)
            .join(Request, RequestDetail.pedido_id == Request.id)
            .join(RequestState, Request.estado_pedido_id == RequestState.id)
            .join(Staff, RequestDetail.persona_id == Staff.id)
            .where(RequestState.nombre == ESTADO_AUTORIZADO)
            .where(cls.autorizada.is_(True))
            .options(
                selectinload(cls.entrega_detalle),
                selectinload(cls.pedido_detalle).options(
                    selectinload(RequestDetail.persona),
                    selectinload(RequestDetail.tipo_comida),
                    selectinload(RequestDetail.tipo_menu),
                    selectinload(RequestDetail.pedido).selectinload(
                        Request.sector),
                ),
            )
            .order_by(Request.fecha, Staff.apellido, Staff.nombre,
                      RequestDetail.tipo_comida_id, cls.id)
        )

    @classmethod
    def comidas_autorizadas(cls, filtros):
        """Select de comidas autorizadas con filtros opcionales (sin ejecutar).

        Incluye filtros de fecha, persona, sector, comida y tipo de menú para
        que la consulta nominal y su exportación CSV usen los mismos criterios.
        """
        from app.database.models.request import Request, RequestDetail
        from app.database.models.staff import Staff

        stmt = cls._comidas_base()
        if "fecha" in filtros:
            stmt = stmt.where(Request.fecha == filtros["fecha"])
        if "fecha_inicio" in filtros:
            stmt = stmt.where(Request.fecha >= filtros["fecha_inicio"])
        if "fecha_fin" in filtros:
            stmt = stmt.where(Request.fecha <= filtros["fecha_fin"])
        if "dni" in filtros:
            stmt = stmt.where(Staff.dni == filtros["dni"])
        if "nombre" in filtros:
            stmt = stmt.where(db.or_(cls._like(Staff.nombre, filtros["nombre"]),
                                     cls._like(Staff.apellido, filtros["nombre"])))
        if "sector_id" in filtros:
            stmt = stmt.where(Request.sector_id == filtros["sector_id"])
        if "tipo_comida_id" in filtros:
            stmt = stmt.where(
                RequestDetail.tipo_comida_id == filtros["tipo_comida_id"])
        if "tipo_menu_id" in filtros:
            stmt = stmt.where(RequestDetail.tipo_menu_id == filtros["tipo_menu_id"])
        return stmt

    @classmethod
    def listar_comidas_autorizadas(cls, filtros):
        """Ejecuta la consulta de comidas autorizadas para lectura."""
        return db.session.scalars(cls.comidas_autorizadas(filtros)).all()

    @classmethod
    def de_persona(cls, persona_id, fecha):
        """Comidas autorizadas de una persona en una fecha (lista ejecutada)."""
        from app.database.models.request import Request
        from app.database.models.staff import Staff

        stmt = (cls._comidas_base()
                .where(Staff.id == persona_id)
                .where(Request.fecha == fecha))
        return db.session.scalars(stmt).all()

    @classmethod
    def de_personas_y_comida(cls, persona_ids, tipo_comida_id: int, fecha):
        """Solicitudes autorizadas de esas personas para esa comida y fecha."""
        from app.database.models.catalogues import RequestState
        from app.database.models.request import Request, RequestDetail

        stmt = (
            db.select(cls)
            .join(RequestDetail, cls.pedido_detalle_id == RequestDetail.id)
            .join(Request, RequestDetail.pedido_id == Request.id)
            .join(RequestState, Request.estado_pedido_id == RequestState.id)
            .where(RequestState.nombre == ESTADO_AUTORIZADO)
            .where(cls.autorizada.is_(True))
            .where(Request.fecha == fecha)
            .where(RequestDetail.tipo_comida_id == tipo_comida_id)
            .where(RequestDetail.persona_id.in_(persona_ids))
            .options(
                selectinload(cls.entrega_detalle),
                selectinload(cls.pedido_detalle),
            )
            .order_by(cls.id)
        )
        return db.session.scalars(stmt).all()
