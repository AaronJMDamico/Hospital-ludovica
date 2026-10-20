"""Modelos de pedidos de comida y su detalle nominado."""
from datetime import datetime

from sqlalchemy import Date, and_, case, cast, func
from sqlalchemy.orm import selectinload

from app.database.models.catalogues import FoodType, RequestState

from app.extensions import db

# Agrupamientos válidos: viven junto a la consulta que los implementa
TEMPORALES = {"dia": "day", "semana": "week", "mes": "month"}
ENTIDADES = {"sector", "comida", "tipo_menu"}
AGRUPAMIENTOS = set(TEMPORALES) | ENTIDADES


class Request(db.Model):
    """Pedido de comidas de un sector para una fecha determinada."""

    __tablename__ = "pedido"
    __table_args__ = (
        db.UniqueConstraint("sector_id", "fecha",
                            name="uq_pedido_sector_fecha"),
    )

    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False, index=True)
    fecha_creacion = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False)
    fecha_modificacion = db.Column(db.DateTime, onupdate=datetime.utcnow)

    sector_id = db.Column(db.Integer, db.ForeignKey(
        "sector.id"), nullable=False)
    estado_pedido_id = db.Column(
        db.Integer, db.ForeignKey("estado_pedido.id"), nullable=False, index=True
    )
    creado_por_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), nullable=False)
    modificado_por_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), nullable=True
    )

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
        "RequestDetail", back_populates="pedido", cascade="all, delete-orphan"
    )
    autorizacion = db.relationship(
        "Authorization", back_populates="pedido", uselist=False
    )

    @classmethod
    def _condiciones_autorizacion(cls, filtros):
        """Construye condiciones para las consultas de autorización."""
        from app.database.models.catalogues import RequestState

        condiciones = []
        if filtros.get("fecha_desde"):
            condiciones.append(cls.fecha >= filtros["fecha_desde"])
        if filtros.get("fecha_hasta"):
            condiciones.append(cls.fecha <= filtros["fecha_hasta"])
        if filtros.get("sector_id"):
            condiciones.append(cls.sector_id == filtros["sector_id"])
        if filtros.get("estado"):
            nombre = filtros["estado"].capitalize()
            condiciones.append(
                cls.estado_pedido.has(RequestState.nombre == nombre)
            )
        detalle = []
        if filtros.get("tipo_comida_id"):
            detalle.append(
                RequestDetail.tipo_comida_id == filtros["tipo_comida_id"]
            )
        if filtros.get("tipo_menu_id"):
            detalle.append(RequestDetail.tipo_menu_id ==
                           filtros["tipo_menu_id"])
        if detalle:
            condiciones.append(cls.detalles.any(and_(*detalle)))
        return condiciones

    @classmethod
    def listar_para_autorizacion(cls, filtros, pagina, por_pagina):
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
    def fechas_con_pedidos_para_autorizacion(cls, filtros, pagina, por_pagina):
        """Devuelve fechas con pedidos y sus cantidades por estado."""
        from app.database.models.catalogues import RequestState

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

    @classmethod
    def find_by_id(cls, pedido_id: int) -> "Request | None":
        """Busca un pedido por ID."""
        return db.session.get(cls, pedido_id)

    @classmethod
    def por_id_bloqueado(cls, pedido_id):
        """Busca un pedido por ID y bloquea su fila durante la transacción."""
        return db.session.execute(
            db.select(cls).where(cls.id == pedido_id).with_for_update()
        ).scalar_one_or_none()

    @classmethod
    def find_by_id_locked(cls, pedido_id: int,
                          sector_id: int | None = None) -> "Request | None":
        """Busca el pedido bloqueando la fila; con sector_id, solo si es de ese sector."""
        stmt = db.select(cls).where(cls.id == pedido_id).with_for_update()
        if sector_id is not None:
            stmt = stmt.where(cls.sector_id == sector_id)
        return db.session.scalar(stmt)

    @classmethod
    def fechas_existentes(cls, sector_id: int, fechas) -> list:
        """Fechas de ``fechas`` en las que el sector ya tiene un pedido."""
        return db.session.scalars(
            db.select(cls.fecha).where(
                cls.sector_id == sector_id, cls.fecha.in_(fechas)
            )
        ).all()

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
    def condiciones_filtro(cls, sector_id: int, filtros: dict) -> list:
        """Condiciones WHERE comunes al listado y al resumen de pedidos."""
        condiciones = [cls.sector_id == sector_id]
        if filtros.get("fecha_inicio") is not None:
            condiciones.append(cls.fecha >= filtros["fecha_inicio"])
        if filtros.get("fecha_fin") is not None:
            condiciones.append(cls.fecha <= filtros["fecha_fin"])
        if filtros.get("estado") is not None:
            condiciones.append(cls.estado_pedido.has(nombre=filtros["estado"]))
        if filtros.get("tipo_comida") is not None:
            condiciones.append(cls.detalles.any(
                RequestDetail.tipo_comida.has(nombre=filtros["tipo_comida"])))
        if filtros.get("tipo_menu") is not None:
            condiciones.append(cls.detalles.any(
                RequestDetail.tipo_menu.has(nombre=filtros["tipo_menu"])))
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

    def __repr__(self):
        return f"<Pedido sector_id={self.sector_id} fecha={self.fecha}>"


class RequestDetail(db.Model):
    """Solicitud nominada de una comida para una persona dentro de un pedido."""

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
    condicion_id = db.Column(
        db.Integer, db.ForeignKey("condicion_solicitud.id"), nullable=False
    )

    pedido = db.relationship("Request", back_populates="detalles")
    tipo_comida = db.relationship("FoodType", back_populates="pedido_detalles")
    persona = db.relationship("Staff", back_populates="pedido_detalles")
    tipo_menu = db.relationship("MenuType", back_populates="pedido_detalles")
    condicion = db.relationship(
        "RequestCondition", back_populates="pedido_detalles")

    autorizacion_detalle = db.relationship(
        "AuthorizationDetail", back_populates="pedido_detalle", uselist=False
    )

    @classmethod
    def contar_con_condicion(cls, sector_id: int, fecha, tipo_comida_id: int,
                             condicion: str, excluir_pedido_id: int | None = None) -> int:
        """Cuenta los detalles del sector, fecha y comida con esa condición."""
        stmt = (
            db.select(db.func.count(cls.id))
            .join(Request, Request.id == cls.pedido_id)
            .where(
                Request.sector_id == sector_id,
                Request.fecha == fecha,
                cls.tipo_comida_id == tipo_comida_id,
                cls.condicion.has(nombre=condicion),
            )
        )
        if excluir_pedido_id is not None:
            stmt = stmt.where(Request.id != excluir_pedido_id)
        return int(db.session.scalar(stmt) or 0)

    @classmethod
    def conteo_por_comida(cls, sector_id: int, filtros: dict) -> list:
        """Filas (comida, cantidad de solicitudes) dentro del filtro."""
        stmt = (
            db.select(FoodType.nombre, db.func.count(cls.id))
            .join(cls, cls.tipo_comida_id == FoodType.id)
            .join(Request, Request.id == cls.pedido_id)
            .where(*Request.condiciones_filtro(sector_id, filtros))
            .group_by(FoodType.nombre)
        )
        if filtros.get("tipo_comida") is not None:
            stmt = stmt.where(FoodType.nombre == filtros["tipo_comida"])
        return db.session.execute(stmt).all()

    def __repr__(self):
        return (
            f"<PedidoDetalle pedido_id={self.pedido_id} "
            f"persona_id={self.persona_id}>"
        )

    @staticmethod
    def _dimension(nombre):
        """Columnas, orden, joins y extractor para un agrupamiento."""
        from app.database.models.catalogues import FoodType, MenuType
        from app.database.models.sector import Sector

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
                tipo_comida_id=None, tipo_menu_id=None, agrupar=()):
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
            for tabla, condicion in joins:
                stmt = stmt.join(tabla, condicion)

        if desde:
            stmt = stmt.where(Request.fecha >= desde)
        if hasta:
            stmt = stmt.where(Request.fecha <= hasta)
        if sector_id:
            stmt = stmt.where(Request.sector_id == sector_id)
        if tipo_comida_id:
            stmt = stmt.where(cls.tipo_comida_id == tipo_comida_id)
        if tipo_menu_id:
            stmt = stmt.where(cls.tipo_menu_id == tipo_menu_id)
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
