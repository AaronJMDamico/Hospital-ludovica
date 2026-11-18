"""Modelos de pedidos de comida y su detalle nominado."""
from datetime import datetime, timezone

from sqlalchemy import Date, and_, case, cast, func
from sqlalchemy.orm import selectinload

from app.database.models.catalogues import FoodType, MenuType, RequestState
from app.database.models.history import OperationHistory
from app.database.models.sector import Sector
from app.extensions import db

# Agrupamientos válidos: viven junto a la consulta que los implementa
TEMPORALES = {"dia": "day", "semana": "week", "mes": "month"}
ENTIDADES = {"sector", "comida", "tipo_menu", "condicion"}
AGRUPAMIENTOS = set(TEMPORALES) | ENTIDADES

# Valor interno (no es válido como filtro de la API) para las solicitudes sin
# condición: los almuerzos de residentes generados por Alimentación.
SIN_CONDICION = "sin_condicion"

# Traduce el valor del filtro de la API al nombre guardado en la tabla
# condicion_solicitud (la base guarda "Excepcion" sin tilde).
NOMBRE_CONDICION = {"regular": "Regular", "excepcion": "Excepcion"}


class Request(db.Model):
    """Pedido de comidas de un sector para una fecha determinada."""

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "pedido"
    __table_args__ = (
        db.UniqueConstraint("sector_id", "fecha",
                            name="uq_pedido_sector_fecha"),
    )

    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False, index=True)
    fecha_creacion = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=lambda: datetime.now(timezone.utc))

    sector_id = db.Column(db.Integer, db.ForeignKey("sector.id"), nullable=False)
    estado_pedido_id = db.Column(db.Integer, db.ForeignKey("estado_pedido.id"), nullable=False, index=True)
    creado_por_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    modificado_por_id = db.Column(db.Integer, db.ForeignKey("usuario.id"), nullable=True)

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    sector = db.relationship("Sector", back_populates="pedidos")
    estado_pedido = db.relationship("RequestState", back_populates="pedidos")
    creado_por = db.relationship(
        "User", foreign_keys=[creado_por_id], back_populates="pedidos_creados"
    )
    modificado_por = db.relationship(
        "User",
        foreign_keys=[modificado_por_id],
        back_populates="pedidos_modificados",
    )

    detalles = db.relationship(
        "RequestDetail",
        back_populates="pedido",
        cascade="all, delete-orphan",
        order_by="RequestDetail.id",
    )
    autorizacion = db.relationship(
        "Authorization", back_populates="pedido", uselist=False
    )

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        """Representación legible del pedido para depuración."""
        return f"<Pedido sector_id={self.sector_id} fecha={self.fecha}>"

    # ------------------------------------------------------------------
    # Escritura (no confirman: lo decide quien abre la transacción)
    # ------------------------------------------------------------------

    @classmethod
    def crear(cls, fecha, sector_id, estado_id, creado_por_id) -> "Request":
        """Agrega el pedido a la sesión y hace flush para tener su id. No confirma."""
        pedido = cls(
            fecha=fecha,
            sector_id=sector_id,
            estado_pedido_id=estado_id,
            creado_por_id=creado_por_id,
        )
        db.session.add(pedido)
        db.session.flush()
        return pedido

    def vaciar_detalles(self) -> None:
        """Quita todos los detalles y hace flush. No confirma."""
        self.detalles.clear()
        db.session.flush()

    def remover(self) -> None:
        """Marca el pedido para borrarse. No confirma: lo decide quien abre la transacción."""
        db.session.delete(self)

    def quitar_detalles(self, detalles: list["RequestDetail"]) -> None:
        """Quita del pedido los detalles indicados y hace flush sin confirmar.

        Args:
            detalles: Filas de detalle que deben dejar de pertenecer al pedido.

        Returns:
            None.
        """
        for detalle in detalles:
            if detalle in self.detalles:
                self.detalles.remove(detalle)
        db.session.flush()

    def registrar_operacion(self, usuario_id: int, accion: str,
                            detalle: dict | None = None) -> None:
        """Agrega al historial una operación realizada sobre este pedido.

        El registro queda en la sesión actual para confirmarse o revertirse
        junto con la transacción que abrió el service.

        Args:
            usuario_id: Identificador del usuario que realizó la operación.
            accion: Acción de auditoría, por ejemplo ``crear`` o ``eliminar``.
            detalle: Información complementaria serializable de la operación.

        Returns:
            None.
        """
        OperationHistory.registrar(
            usuario_id=usuario_id,
            entidad="pedido",
            entidad_id=self.id,
            accion=accion,
            detalle=detalle,
        )

    # ------------------------------------------------------------------
    # Búsquedas por clave (un solo pedido)
    # ------------------------------------------------------------------

    @classmethod
    def find_by_id(cls, pedido_id: int) -> "Request | None":
        """Busca un pedido por ID."""
        return db.session.get(cls, pedido_id)

    @classmethod
    def find_by_id_locked(cls, pedido_id: int,
                          sector_id: int | None = None) -> "Request | None":
        """Busca el pedido bloqueando la fila; con sector_id, solo si es de ese sector."""
        stmt = db.select(cls).where(cls.id == pedido_id).with_for_update()
        if sector_id is not None:
            stmt = stmt.where(cls.sector_id == sector_id)
        return db.session.scalar(stmt)

    @classmethod
    def por_id_bloqueado(cls, pedido_id: int) -> "Request | None":
        """Busca un pedido por ID y bloquea su fila durante la transacción.

        Equivale a ``find_by_id_locked(pedido_id)``; se conserva porque lo usa
        el service de autorizaciones.
        """
        return cls.find_by_id_locked(pedido_id)

    @classmethod
    def find_loaded(cls, sector_id: int, pedido_id: int) -> "Request | None":
        """Pedido del sector con detalles, estado y sector cargados."""
        return db.session.scalar(
            db.select(cls)
            .where(cls.id == pedido_id, cls.sector_id == sector_id)
            .options(
                selectinload(cls.detalles).options(
                    selectinload(RequestDetail.persona),
                    selectinload(RequestDetail.tipo_comida),
                    selectinload(RequestDetail.tipo_menu),
                    selectinload(RequestDetail.condicion),
                    selectinload(RequestDetail.autorizacion_detalle),
                ),
                selectinload(cls.estado_pedido),
                selectinload(cls.sector),
            )
        )

    @classmethod
    def fechas_existentes(cls, sector_id: int, fechas) -> list:
        """Fechas de ``fechas`` en las que el sector ya tiene un pedido."""
        return db.session.scalars(
            db.select(cls.fecha).where(
                cls.sector_id == sector_id, cls.fecha.in_(fechas)
            )
        ).all()

    @classmethod
    def por_sector_y_fechas(cls, sector_id: int, fechas) -> dict:
        """Pedidos del sector en esas fechas, como ``{fecha: pedido}``."""
        pedidos = db.session.scalars(
            db.select(cls).where(cls.sector_id == sector_id, cls.fecha.in_(fechas))
        ).all()
        return {pedido.fecha: pedido for pedido in pedidos}

    def agregar_detalles(self, solicitudes: list[dict]) -> list["RequestDetail"]:
        """Agrega solicitudes al pedido, hace flush y las devuelve. No confirma."""
        nuevos = [RequestDetail(**datos) for datos in solicitudes]
        self.detalles.extend(nuevos)
        db.session.flush()
        return nuevos

    @classmethod
    def conflictos_por_fecha(cls, sector_id: int, fechas) -> list[tuple]:
        """Devuelve las fechas ocupadas y sus IDs para un sector.

        Args:
            sector_id: Identificador del sector autenticado.
            fechas: Fechas del período que se quiere verificar.

        Returns:
            Tuplas ``(fecha, request_id)`` ordenadas ascendentemente.
        """
        return db.session.execute(
            db.select(cls.fecha, cls.id)
            .where(cls.sector_id == sector_id, cls.fecha.in_(fechas))
            .order_by(cls.fecha.asc(), cls.id.asc())
        ).all()

    @classmethod
    def conflictos_residentes(cls, persona_ids, fechas, comida_ids,
                              sector_id: int,
                              excluir_pedido_id: int | None = None) -> list[tuple]:
        """Busca asignaciones cruzadas de Residentes en una consulta.

        Devuelve solicitudes de las personas, fechas y comidas indicadas que
        pertenecen a otro sector y a pedidos cuyo estado no sea Rechazado.

        Args:
            persona_ids: IDs de Residentes incluidos en la carga.
            fechas: Fechas del período que se está validando.
            comida_ids: IDs de comidas solicitadas.
            sector_id: Sector del Jefe autenticado, que se excluye.
            excluir_pedido_id: Pedido actual que se excluye durante un PUT.

        Returns:
            Tuplas con ID y nombre de la persona, fecha, IDs y nombre de la
            comida y sector asignado.
        """
        from app.database.models.staff import Staff

        consulta = (
            db.select(
                Staff.id,
                Staff.nombre,
                Staff.apellido,
                cls.fecha,
                FoodType.id,
                FoodType.nombre,
                Sector.id,
                Sector.nombre,
            )
            .select_from(RequestDetail)
            .join(cls, RequestDetail.pedido_id == cls.id)
            .join(Staff, RequestDetail.persona_id == Staff.id)
            .join(FoodType, RequestDetail.tipo_comida_id == FoodType.id)
            .join(Sector, cls.sector_id == Sector.id)
            .join(RequestState, cls.estado_pedido_id == RequestState.id)
            .where(
                Staff.id.in_(persona_ids),
                cls.fecha.in_(fechas),
                RequestDetail.tipo_comida_id.in_(comida_ids),
                cls.sector_id != sector_id,
                RequestState.nombre != "Rechazado",
            )
        )
        if excluir_pedido_id is not None:
            consulta = consulta.where(cls.id != excluir_pedido_id)
        return db.session.execute(
            consulta.order_by(
                cls.fecha.asc(), Staff.apellido.asc(), Staff.nombre.asc(),
                Staff.id.asc(), FoodType.id.asc(), Sector.id.asc(),
            )
        ).all()

    # ------------------------------------------------------------------
    # Listados y resumen del Jefe de Servicio (por sector)
    # ------------------------------------------------------------------

    @classmethod
    def condiciones_filtro(cls, sector_id: int, filtros: dict) -> list:
        """Construye condiciones comunes al listado y al resumen de pedidos.

        Los filtros de comida y menú se aplican a un único detalle para que
        un pedido solo coincida cuando una misma solicitud satisface ambos.

        Args:
            sector_id: Sector autenticado que delimita los pedidos.
            filtros: Filtros normalizados de fecha, comida, menú y estado.

        Returns:
            Lista de expresiones SQLAlchemy para la cláusula WHERE.

        Raises:
            No lanza excepciones.
        """
        condiciones = [cls.sector_id == sector_id]
        if filtros.get("fecha_inicio") is not None:
            condiciones.append(cls.fecha >= filtros["fecha_inicio"])
        if filtros.get("fecha_fin") is not None:
            condiciones.append(cls.fecha <= filtros["fecha_fin"])
        if filtros.get("estado") is not None:
            condiciones.append(cls.estado_pedido.has(nombre=filtros["estado"]))
        filtros_detalle = []
        if filtros.get("tipo_comida") is not None:
            filtros_detalle.append(
                RequestDetail.tipo_comida.has(nombre=filtros["tipo_comida"])
            )
        if filtros.get("tipo_menu") is not None:
            filtros_detalle.append(
                RequestDetail.tipo_menu.has(nombre=filtros["tipo_menu"])
            )
        if filtros_detalle:
            condiciones.append(cls.detalles.any(and_(*filtros_detalle)))
        return condiciones

    @classmethod
    def consulta_sector(cls, sector_id: int, filtros: dict):
        """Select del listado de pedidos del sector (sin ejecutar ni paginar)."""
        return (
            db.select(cls)
            .where(*cls.condiciones_filtro(sector_id, filtros))
            .options(
                selectinload(cls.detalles).options(
                    selectinload(RequestDetail.tipo_comida),
                    selectinload(RequestDetail.tipo_menu),
                    selectinload(RequestDetail.condicion),
                    selectinload(RequestDetail.autorizacion_detalle),
                ),
                selectinload(cls.estado_pedido),
                selectinload(cls.sector),
            )
            .order_by(cls.fecha.desc(), cls.id.desc())
        )

    @classmethod
    def paginar_sector(cls, sector_id: int, filtros: dict,
                       page: int = 1, per_page: int = 25):
        """Página de pedidos del sector con los filtros indicados."""
        return db.paginate(
            cls.consulta_sector(sector_id, filtros),
            page=max(page, 1),
            per_page=per_page,
            error_out=False,
        )

    @classmethod
    def conteo_por_estado(cls, sector_id: int, filtros: dict) -> list:
        """Filas (estado, cantidad de pedidos) dentro del filtro."""
        return db.session.execute(
            db.select(RequestState.nombre, db.func.count(cls.id))
            .join(cls, cls.estado_pedido_id == RequestState.id)
            .where(*cls.condiciones_filtro(sector_id, filtros))
            .group_by(RequestState.nombre)
        ).all()

    # ------------------------------------------------------------------
    # Listados para el Servicio de Alimentación (autorizaciones)
    # ------------------------------------------------------------------

    @classmethod
    def _condiciones_autorizacion(cls, filtros: dict) -> list:
        """Construye condiciones para las consultas de autorización."""
        condiciones = []
        if filtros.get("fecha_desde"):
            condiciones.append(cls.fecha >= filtros["fecha_desde"])
        if filtros.get("fecha_hasta"):
            condiciones.append(cls.fecha <= filtros["fecha_hasta"])
        if filtros.get("sector_id"):
            condiciones.append(cls.sector_id == filtros["sector_id"])
        if filtros.get("estado"):
            condiciones.append(cls.estado_pedido.has(RequestState.nombre == filtros["estado"]))
        detalle = []
        if filtros.get("tipo_comida_id"):
            detalle.append(
                RequestDetail.tipo_comida_id == filtros["tipo_comida_id"]
            )
        if filtros.get("tipo_menu_id"):
            detalle.append(RequestDetail.tipo_menu_id ==
                           filtros["tipo_menu_id"])
        if filtros.get("condicion"):
            detalle.append(RequestDetail.condicion.has(nombre=filtros["condicion"]))
        if detalle:
            condiciones.append(cls.detalles.any(and_(*detalle)))
        return condiciones

    @classmethod
    def listar_para_autorizacion(cls, filtros: dict, pagina: int, por_pagina: int):
        """Lista pedidos filtrados con sus relaciones para autorización."""
        consulta = db.select(cls).options(
            selectinload(cls.detalles).options(
                selectinload(RequestDetail.autorizacion_detalle),
                selectinload(RequestDetail.tipo_comida),
                selectinload(RequestDetail.tipo_menu),
            ),
            selectinload(cls.sector),
            selectinload(cls.estado_pedido),
        )
        consulta = consulta.where(*cls._condiciones_autorizacion(filtros))
        consulta = consulta.order_by(cls.fecha.desc(), cls.sector_id, cls.id)
        return db.paginate(
            consulta, page=pagina, per_page=por_pagina, error_out=False
        )

    @classmethod
    def fechas_con_pedidos_para_autorizacion(cls, filtros: dict, pagina: int,
                                             por_pagina: int):
        """Devuelve fechas con pedidos y sus cantidades por estado."""
        consulta = db.select(
            cls.fecha, RequestState.nombre, func.count(cls.id)
        ).join(RequestState, cls.estado_pedido_id == RequestState.id)
        consulta = consulta.where(*cls._condiciones_autorizacion(filtros))
        consulta = consulta.group_by(cls.fecha, RequestState.nombre).order_by(
            cls.fecha.desc()
        )
        por_fecha = {}
        for fecha, estado, cantidad in db.session.execute(consulta).all():
            fila = por_fecha.setdefault(
                fecha,
                {"fecha": fecha, "pedidos": 0, "confirmado": 0,
                 "autorizado": 0, "rechazado": 0},
            )
            fila["pedidos"] += cantidad
            fila[estado.lower()] = cantidad
        filas = list(por_fecha.values())
        inicio = (pagina - 1) * por_pagina
        return filas[inicio:inicio + por_pagina], len(filas)

    @classmethod
    def fechas_vecinas_para_autorizacion(cls, filtros: dict, desde, hasta):
        """Fecha con pedidos inmediatamente anterior a ``desde`` y posterior a ``hasta``.

        Respeta los mismos filtros que el listado, ignorando su rango de fechas.
        Devuelve ``(anterior, siguiente)``; cada uno es None si no existe.
        """
        condiciones = cls._condiciones_autorizacion(
            {**filtros, "fecha_desde": None, "fecha_hasta": None}
        )
        anterior = db.session.scalar(
            db.select(func.max(cls.fecha)).where(*condiciones, cls.fecha < desde)
        )
        siguiente = db.session.scalar(
            db.select(func.min(cls.fecha)).where(*condiciones, cls.fecha > hasta)
        )
        return anterior, siguiente

    @property
    def esta_pendiente(self) -> bool:
        """Un pedido Confirmado espera su autorización."""
        return self.estado_pedido.nombre == RequestState.CONFIRMADO


class RequestDetail(db.Model):
    """Solicitud nominada de una comida para una persona dentro de un pedido."""

    # ------------------------------------------------------------------
    # Tabla y columnas
    # ------------------------------------------------------------------

    __tablename__ = "pedido_detalle"
    __table_args__ = (
        db.UniqueConstraint(
            "pedido_id",
            "tipo_comida_id",
            "persona_id",
            name="uq_pedido_detalle_persona_comida",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    pedido_id = db.Column(
        db.Integer, db.ForeignKey("pedido.id", ondelete="CASCADE"), nullable=False
    )
    tipo_comida_id = db.Column(
        db.Integer, db.ForeignKey("tipo_comida.id"), nullable=False
    )
    persona_id = db.Column(db.Integer, db.ForeignKey(
        "personal.id"), nullable=False)
    tipo_menu_id = db.Column(db.Integer, db.ForeignKey(
        "tipo_menu.id"), nullable=False)
    # None en los almuerzos de residentes: no son ni Regular ni Excepción.
    condicion_id = db.Column(
        db.Integer, db.ForeignKey("condicion_solicitud.id"), nullable=True
    )

    # ------------------------------------------------------------------
    # Relaciones
    # ------------------------------------------------------------------

    pedido = db.relationship("Request", back_populates="detalles")
    tipo_comida = db.relationship("FoodType", back_populates="pedido_detalles")
    persona = db.relationship("Staff", back_populates="pedido_detalles")
    tipo_menu = db.relationship("MenuType", back_populates="pedido_detalles")
    condicion = db.relationship(
        "RequestCondition", back_populates="pedido_detalles")

    autorizacion_detalle = db.relationship(
        "AuthorizationDetail", back_populates="pedido_detalle", uselist=False
    )

    # ------------------------------------------------------------------
    # Representación
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        """Representación legible del detalle para depuración."""
        return (
            f"<PedidoDetalle pedido_id={self.pedido_id} "
            f"persona_id={self.persona_id}>"
        )

    # ------------------------------------------------------------------
    # Consultas para clasificar por cupo (Regular / Excepción)
    # ------------------------------------------------------------------

    @classmethod
    def comidas_asignadas(cls, tipo_comida_id: int, fechas, persona_ids,
                          excluir_estado: str) -> dict:
        """``{(persona_id, fecha): nombre_del_sector}`` de comidas ya asignadas.

        Ignora los pedidos en el estado ``excluir_estado`` (Rechazado).
        """
        if not persona_ids:
            return {}
        filas = db.session.execute(
            db.select(cls.persona_id, Request.fecha, Sector.nombre)
            .join(Request, cls.pedido_id == Request.id)
            .join(Sector, Request.sector_id == Sector.id)
            .join(RequestState, Request.estado_pedido_id == RequestState.id)
            .where(
                cls.tipo_comida_id == tipo_comida_id,
                cls.persona_id.in_(persona_ids),
                Request.fecha.in_(fechas),
                RequestState.nombre != excluir_estado,
            )
        ).all()
        return {(persona_id, fecha): sector for persona_id, fecha, sector in filas}


    # ------------------------------------------------------------------
    # Resumen del Jefe de Servicio
    # ------------------------------------------------------------------

    @classmethod
    def conteo_por_comida(cls, sector_id: int, filtros: dict) -> list:
        """Cuenta nominaciones por comida que cumplen los filtros de detalle.

        Args:
            sector_id: Sector autenticado que delimita los pedidos.
            filtros: Filtros normalizados aplicados al listado.

        Returns:
            Filas con el nombre de comida y la cantidad de solicitudes.

        Raises:
            No lanza excepciones.
        """
        stmt = (
            db.select(FoodType.nombre, db.func.count(cls.id))
            .join(cls, cls.tipo_comida_id == FoodType.id)
            .join(Request, Request.id == cls.pedido_id)
            .where(*Request.condiciones_filtro(sector_id, filtros))
            .group_by(FoodType.nombre)
        )
        if filtros.get("tipo_comida") is not None:
            stmt = stmt.where(FoodType.nombre == filtros["tipo_comida"])
        if filtros.get("tipo_menu") is not None:
            stmt = stmt.where(
                cls.tipo_menu.has(nombre=filtros["tipo_menu"])
            )
        return db.session.execute(stmt).all()

    # ------------------------------------------------------------------
    # Resumen general (pedidas, autorizadas y entregadas)
    # ------------------------------------------------------------------

    @staticmethod
    def _dimension(nombre: str):
        """Columnas, orden, joins y extractor para un agrupamiento."""
        if nombre in TEMPORALES:
            periodo = cast(
                func.date_trunc(TEMPORALES[nombre], Request.fecha), Date
            ).label(nombre)
            # Devuelve un objeto date; serializarlo es tarea del servicio
            return [periodo], [periodo], [], lambda m: m[nombre]

        if nombre == "sector":
            tabla, id_col, nom_col = Sector, Sector.id, Sector.nombre
            union = Request.sector_id == Sector.id
        elif nombre == "comida":
            tabla, id_col, nom_col = FoodType, FoodType.id, FoodType.nombre
            union = RequestDetail.tipo_comida_id == FoodType.id
        elif nombre == "condicion":
            from app.database.models.catalogues import RequestCondition

            condicion = func.coalesce(RequestCondition.nombre, "Sin condicion")
            return (
                [condicion.label("condicion_nombre")],
                [condicion.label("condicion_nombre")],
                [(RequestCondition, RequestDetail.condicion_id == RequestCondition.id, True)],
                lambda m: m["condicion_nombre"],
            )
        else:  # tipo_menu
            tabla, id_col, nom_col = MenuType, MenuType.id, MenuType.nombre
            union = RequestDetail.tipo_menu_id == MenuType.id

        c_id = id_col.label(f"{nombre}_id")
        c_nom = nom_col.label(f"{nombre}_nombre")
        return (
            [c_id, c_nom], [c_nom, c_id], [(tabla, union)],
            lambda m: {"id": m[f"{nombre}_id"],
                       "nombre": m[f"{nombre}_nombre"]},
        )

    @classmethod
    def resumen(cls, desde=None, hasta=None, sector_id=None,
                tipo_comida_id=None, tipo_menu_id=None, agrupar=(),
                condicion=None, sector_ids=None,
                excluir_sector_ids=None, estado=None) -> list:
        """Conteos de comidas pedidas, autorizadas y entregadas, agrupados.

        Devuelve una lista de dicts: {"grupo", "pedidas", "autorizadas",
        "entregadas"}. Sin ``agrupar`` devuelve una sola fila de totales.
        """
        from app.database.models.authorization import AuthorizationDetail
        from app.database.models.delivery import DeliveryDetail

        pedidas = func.count(cls.id).label("pedidas")
        autorizadas = func.count(
            case((AuthorizationDetail.autorizada.is_(True), 1))
        ).label("autorizadas")
        entregadas = func.count(DeliveryDetail.id).label("entregadas")

        dimensiones = [(n, *cls._dimension(n)) for n in agrupar]
        columnas = [c for _, cols, _, _, _ in dimensiones for c in cols]
        orden = [o for _, _, ord_, _, _ in dimensiones for o in ord_]

        stmt = (
            db.select(*columnas, pedidas, autorizadas, entregadas)
            .select_from(cls)
            .join(Request, cls.pedido_id == Request.id)
            .outerjoin(AuthorizationDetail,
                       AuthorizationDetail.pedido_detalle_id == cls.id)
            .outerjoin(DeliveryDetail,
                       DeliveryDetail.autorizacion_detalle_id == AuthorizationDetail.id)
        )
        for _, _, _, joins, _ in dimensiones:
            for join in joins:
                tabla, union = join[:2]  # no reutilizar el nombre "condicion"
                externo = len(join) > 2 and join[2]
                stmt = (
                    stmt.outerjoin(tabla, union)
                    if externo else stmt.join(tabla, union)
                )

        if desde:
            stmt = stmt.where(Request.fecha >= desde)
        if hasta:
            stmt = stmt.where(Request.fecha <= hasta)
        if estado:
            stmt = stmt.where(Request.estado_pedido.has(nombre=estado))
        if sector_id:
            stmt = stmt.where(Request.sector_id == sector_id)
        if tipo_comida_id:
            stmt = stmt.where(cls.tipo_comida_id == tipo_comida_id)
        if tipo_menu_id:
            stmt = stmt.where(cls.tipo_menu_id == tipo_menu_id)
        if condicion in {"regular", "excepcion"}:
            stmt = stmt.where(
                cls.condicion.has(nombre=(
                    "Regular" if condicion == "regular" else "Excepcion"
                ))
            )
        elif condicion == SIN_CONDICION:
            stmt = stmt.where(cls.condicion_id.is_(None))
        if sector_ids is not None:
            stmt = stmt.where(Request.sector_id.in_(sector_ids))
        if excluir_sector_ids:
            stmt = stmt.where(Request.sector_id.not_in(excluir_sector_ids))
        if columnas:
            stmt = stmt.group_by(*columnas).order_by(*orden)

        filas = []
        for fila in db.session.execute(stmt):
            m = fila._mapping
            filas.append({
                "grupo": {n: extraer(m) for n, _, _, _, extraer in dimensiones},
                "pedidas": m["pedidas"],
                "autorizadas": m["autorizadas"],
                "entregadas": m["entregadas"],
            })
        return filas
