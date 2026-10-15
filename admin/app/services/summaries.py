"""Servicio de resúmenes: pedidos, autorizaciones y entregas de comidas.

Decisiones de diseño generales
------------------------------
* Los tres resúmenes comparten el MISMO conjunto de filtros y de
  agrupamientos, así que comparten una única consulta. Cada resumen solo
  decide qué columnas de esa consulta expone (ver ``METRICAS``).
* La unidad que se cuenta es la *comida solicitada nominalmente*, es decir,
  una fila de ``RequestDetail`` (pedido_detalle). La cadena de tablas es
  1:1 en cada eslabón (pedido_detalle -> autorizacion_detalle ->
  entrega_detalle, los tres con ``unique=True``), por lo que los JOIN no
  multiplican filas y los conteos son exactos.
* Todas las fechas, filtros y agrupamientos se basan en ``Request.fecha``
  (la fecha para la que se pide la comida). Así las tres columnas
  (pedidas / autorizadas / entregadas) hablan del mismo "día de comida" y
  son comparables entre sí.
* Los tipos de menú y de comida se toman del pedido original
  (``RequestDetail``). ``DeliveryDetail.tipo_menu_id`` puede diferir si en
  la entrega se cambió el menú, pero mezclarlos haría que una misma comida
  apareciera en dos grupos distintos según la columna.
* La lógica vive acá y no en el controlador (MVC): el controlador de la API
  y el de la vista web llaman a la misma función.
"""
from dataclasses import asdict, dataclass, replace
from datetime import date

from sqlalchemy import Date, case, cast, func

from app.database.models.authorization import AuthorizationDetail
from app.database.models.catalogues import FoodType, MenuType
from app.database.models.delivery import DeliveryDetail
from app.database.models.request import Request, RequestDetail
from app.database.models.sector import Sector
from app.extensions import db
from app.services.users.management import ReglaError

# --------------------------------------------------------------------------
# Constantes
# --------------------------------------------------------------------------

# Permiso que ya existe en el seed (``resumen_index``). Es la puerta de
# entrada general: sin él no se ve ningún resumen.
PERMISO_RESUMEN = "resumen_index"

# Nombres de rol tal como están en el seed (``ROLES`` en seeds.py).
ROL_ALIMENTACION = "Servicio de Alimentacion"
ROL_JEFE_SERVICIO = "Jefe de Servicio"
ROL_ADMINISTRADOR = "Administrador"
ROL_COMEDOR = "Sector Comedor"
# Qué roles pueden ver cada resumen (según la consigna). El permiso
# ``resumen_index`` no distingue entre los tres resúmenes, así que esta
# tabla es la que aplica la diferencia: el Jefe solo ve "pedidos".
# Se exige AMBAS cosas (permiso + rol): así, aunque el seed le asigne
# ``resumen_index`` a otro rol (hoy también lo tiene "Sector Comedor"),
# ese rol no accede a datos que la consigna no le concede.
ROLES_POR_RESUMEN = {
    "pedidos": {ROL_ALIMENTACION, ROL_JEFE_SERVICIO, ROL_ADMINISTRADOR},
    "autorizaciones": {ROL_ALIMENTACION, ROL_ADMINISTRADOR},
    "entregas": {ROL_ALIMENTACION, ROL_ADMINISTRADOR},
}

# Agrupamientos por tiempo -> argumento de ``date_trunc`` de PostgreSQL.
# Solo se puede usar uno a la vez (no tiene sentido agrupar por día y mes).
TEMPORALES = {"dia": "day", "semana": "week", "mes": "month"}

# Agrupamientos por entidad (lista blanca; nunca se usa texto del usuario
# para armar la consulta).
ENTIDADES = {"sector", "comida", "tipo_menu"}

AGRUPAMIENTOS = set(TEMPORALES) | ENTIDADES

# Columnas de cada resumen: (clave en el JSON, etiqueta para la vista web).
METRICAS = {
    "pedidos": [("pedidas", "Pedidas")],
    "autorizaciones": [
        ("pedidas", "Pedidas"),
        ("autorizadas", "Autorizadas"),
        ("diferencia", "Diferencia"),
    ],
    "entregas": [
        ("autorizadas", "Autorizadas"),
        ("entregadas", "Entregadas"),
        ("diferencia", "Diferencia"),
    ],
}


# --------------------------------------------------------------------------
# Errores
# --------------------------------------------------------------------------

class ResumenError(ReglaError):
    """Filtro o agrupamiento inválido (el controlador lo traduce a 400)."""


class ResumenPermisoError(ReglaError):
    """El usuario no puede ver este resumen (el controlador lo traduce a 403)."""


# --------------------------------------------------------------------------
# Filtros
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Filtros:
    """Filtros ya validados y tipados.

    Es ``frozen`` para que el alcance por sector (que reemplaza ``sector_id``)
    se haga creando una copia con ``dataclasses.replace`` y no mutando el
    objeto original: así no hay efectos colaterales difíciles de rastrear.
    """

    desde: date | None = None
    hasta: date | None = None
    sector_id: int | None = None
    tipo_comida_id: int | None = None
    tipo_menu_id: int | None = None
    agrupar: tuple[str, ...] = ()

    def como_dict(self) -> dict:
        """Versión serializable a JSON (fechas como ISO), para devolver los
        filtros efectivamente aplicados en la respuesta."""
        datos = asdict(self)
        datos["desde"] = self.desde.isoformat() if self.desde else None
        datos["hasta"] = self.hasta.isoformat() if self.hasta else None
        datos["agrupar"] = list(self.agrupar)
        return datos


def _parsear_fecha(args, clave):
    """Lee una fecha ISO (AAAA-MM-DD) de los parámetros; ``None`` si falta."""
    texto = (args.get(clave) or "").strip()
    if not texto:
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise ResumenError(
            f"'{clave}' debe ser una fecha con formato AAAA-MM-DD.")


def _parsear_entero(args, clave):
    """Lee un id entero positivo; ``None`` si falta o viene vacío."""
    texto = (args.get(clave) or "").strip()
    if not texto:
        return None
    try:
        valor = int(texto)
    except ValueError:
        raise ResumenError(f"'{clave}' debe ser un número entero.")
    if valor < 1:
        raise ResumenError(f"'{clave}' debe ser un número positivo.")
    return valor


def _parsear_agrupar(args):
    """Lee ``agrupar``; admite ``?agrupar=mes,sector`` y ``?agrupar=mes&agrupar=sector``.

    Se aceptan ambas formas porque el formulario HTML envía el parámetro
    repetido (checkboxes) y un cliente de la API suele preferir la coma.
    Se conserva el orden pedido porque define el orden de las columnas.
    """
    pedidos = []
    for valor in args.getlist("agrupar"):
        pedidos += [p.strip().lower() for p in valor.split(",") if p.strip()]

    agrupar = tuple(dict.fromkeys(pedidos))  # sin repetidos, mantiene orden

    invalidos = [a for a in agrupar if a not in AGRUPAMIENTOS]
    if invalidos:
        raise ResumenError(
            f"Agrupamiento no válido: {', '.join(invalidos)}. "
            f"Opciones: {', '.join(sorted(AGRUPAMIENTOS))}."
        )
    if sum(a in TEMPORALES for a in agrupar) > 1:
        raise ResumenError(
            "Solo se puede agrupar por uno de: dia, semana, mes.")
    return agrupar


def _parsear_filtros(args) -> Filtros:
    """Valida todos los parámetros de query y arma el objeto ``Filtros``."""
    filtros = Filtros(
        desde=_parsear_fecha(args, "desde"),
        hasta=_parsear_fecha(args, "hasta"),
        sector_id=_parsear_entero(args, "sector_id"),
        tipo_comida_id=_parsear_entero(args, "tipo_comida_id"),
        tipo_menu_id=_parsear_entero(args, "tipo_menu_id"),
        agrupar=_parsear_agrupar(args),
    )
    if filtros.desde and filtros.hasta and filtros.desde > filtros.hasta:
        raise ResumenError("'desde' no puede ser posterior a 'hasta'.")
    return filtros


# --------------------------------------------------------------------------
# Permisos y alcance
# --------------------------------------------------------------------------

def _es_jefe_de_servicio(actor) -> bool:
    return _rol_nombre(actor) == ROL_JEFE_SERVICIO


def _rol_nombre(actor):
    return actor.rol.nombre if actor is not None and actor.rol else None


def _verificar_permiso(actor, tipo):
    """Exige permiso ``resumen_index`` Y que el rol pueda ver ese resumen."""
    if tipo not in ROLES_POR_RESUMEN:
        raise ResumenError(f"Resumen desconocido: {tipo}.")
    if (
        actor is None
        or not actor.has_permission(PERMISO_RESUMEN)
        or _rol_nombre(actor) not in ROLES_POR_RESUMEN[tipo]
    ):
        raise ResumenPermisoError("No tiene permiso para ver este resumen.")


def _aplicar_alcance(actor, filtros: Filtros) -> Filtros:
    """Regla de negocio: un Jefe de Servicio solo ve su propio sector.

    * Se SOBRESCRIBE ``sector_id`` en lugar de rechazar el pedido si envió
      otro sector: la consigna dice "se limita", y los filtros efectivos se
      devuelven en la respuesta, por lo que no queda ambigüedad.
    * Un jefe sin sector asignado se rechaza. Sería peligroso dejar
      ``sector_id=None`` porque equivale a "todos los sectores".
    * Se aplica a todos los resúmenes (no solo al de pedidos) como defensa
      en profundidad, por si luego se le otorga otro permiso al rol.
    """
    if _es_jefe_de_servicio(actor):
        if actor.sector_id is None:
            raise ResumenPermisoError(
                "El usuario no tiene un sector asignado.")
        return replace(filtros, sector_id=actor.sector_id)
    return filtros


def tipos_disponibles(actor) -> list[str]:
    """Resúmenes que el usuario puede ver, en orden fijo (pestañas de la vista)."""
    if actor is None or not actor.has_permission(PERMISO_RESUMEN):
        return []
    rol = _rol_nombre(actor)
    return [t for t, roles in ROLES_POR_RESUMEN.items() if rol in roles]


def puede_ver_resumenes(actor) -> bool:
    """Indica si el usuario puede ver al menos un resumen (para el sidebar)."""
    return bool(tipos_disponibles(actor))


# --------------------------------------------------------------------------
# Consulta
# --------------------------------------------------------------------------

def _dimension(nombre):
    """Describe un agrupamiento.

    Devuelve una tupla ``(columnas, orden, joins, extraer)``:

    * ``columnas``: columnas a seleccionar y por las que se agrupa.
    * ``orden``: expresiones para ``ORDER BY`` (se ordena por nombre legible,
      no por id, y por fecha en los temporales).
    * ``joins``: tablas extra necesarias, como pares ``(tabla, condición)``.
      Solo se unen las que hacen falta, para no encarecer la consulta.
    * ``extraer``: función que convierte una fila en el valor JSON del grupo.
    """
    if nombre in TEMPORALES:
        # date_trunc devuelve timestamp; se castea a Date para obtener el
        # primer día del período (el lunes en el caso de la semana, ISO).
        periodo = cast(
            func.date_trunc(TEMPORALES[nombre], Request.fecha), Date
        ).label(nombre)
        return [periodo], [periodo], [], lambda m: m[nombre].isoformat()

    if nombre == "sector":
        tabla, id_col, nom_col = Sector, Sector.id, Sector.nombre
        union = Request.sector_id == Sector.id
    elif nombre == "comida":
        tabla, id_col, nom_col = FoodType, FoodType.id, FoodType.nombre
        union = RequestDetail.tipo_comida_id == FoodType.id
    else:  # tipo_menu
        tabla, id_col, nom_col = MenuType, MenuType.id, MenuType.nombre
        union = RequestDetail.tipo_menu_id == MenuType.id

    # Se devuelven id y nombre: el nombre es para mostrar, el id para que
    # el cliente de la API pueda encadenar otros filtros.
    c_id = id_col.label(f"{nombre}_id")
    c_nom = nom_col.label(f"{nombre}_nombre")
    return (
        [c_id, c_nom],
        [c_nom, c_id],
        [(tabla, union)],
        lambda m: {"id": m[f"{nombre}_id"], "nombre": m[f"{nombre}_nombre"]},
    )


def _consultar(filtros: Filtros) -> list[dict]:
    """Ejecuta la consulta agregada y devuelve una lista de dicts.

    Cada dict tiene ``grupo`` (los valores de agrupamiento) y los tres
    conteos base: ``pedidas``, ``autorizadas`` y ``entregadas``.
    """
    # --- Métricas (siempre las tres; cada resumen elige cuáles mostrar) ---
    # count(expr) ignora NULL: con LEFT JOIN, las comidas sin autorización o
    # sin entrega tienen NULL y no se suman. En ``autorizadas`` el CASE
    # devuelve NULL cuando ``autorizada`` es falso, así que solo cuentan las
    # efectivamente autorizadas (no las rechazadas).
    pedidas = func.count(RequestDetail.id).label("pedidas")
    autorizadas = func.count(
        case((AuthorizationDetail.autorizada.is_(True), 1))
    ).label("autorizadas")
    entregadas = func.count(DeliveryDetail.id).label("entregadas")

    # --- Dimensiones de agrupamiento ---
    dimensiones = [(n, *_dimension(n)) for n in filtros.agrupar]
    columnas = [c for _, cols, _, _, _ in dimensiones for c in cols]
    orden = [o for _, _, ord_, _, _ in dimensiones for o in ord_]

    # --- Consulta base ---
    # RequestDetail es la tabla "madre": cada fila es una comida pedida.
    # Los LEFT JOIN mantienen las comidas que todavía no fueron autorizadas
    # o entregadas, que es justamente lo que se quiere contrastar.
    stmt = (
        db.select(*columnas, pedidas, autorizadas, entregadas)
        .select_from(RequestDetail)
        .join(Request, RequestDetail.pedido_id == Request.id)
        .outerjoin(
            AuthorizationDetail,
            AuthorizationDetail.pedido_detalle_id == RequestDetail.id,
        )
        .outerjoin(
            DeliveryDetail,
            DeliveryDetail.autorizacion_detalle_id == AuthorizationDetail.id,
        )
    )
    for _, _, _, joins, _ in dimensiones:
        for tabla, condicion in joins:
            stmt = stmt.join(tabla, condicion)

    # --- Filtros (todos opcionales, combinables con AND) ---
    if filtros.desde:
        stmt = stmt.where(Request.fecha >= filtros.desde)
    if filtros.hasta:
        stmt = stmt.where(Request.fecha <= filtros.hasta)  # inclusivo
    if filtros.sector_id:
        stmt = stmt.where(Request.sector_id == filtros.sector_id)
    if filtros.tipo_comida_id:
        stmt = stmt.where(RequestDetail.tipo_comida_id == filtros.tipo_comida_id)
    if filtros.tipo_menu_id:
        stmt = stmt.where(RequestDetail.tipo_menu_id == filtros.tipo_menu_id)

    # Sin agrupamiento no hay GROUP BY: el agregado devuelve una sola fila
    # con los totales generales.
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


def _dar_forma(tipo, filas):
    """Deja en cada fila solo las columnas del resumen pedido y calcula
    la diferencia (``pedidas - autorizadas`` o ``autorizadas - entregadas``).

    Devuelve ``(resultados, totales)``. Los totales se suman en Python a
    partir de las filas: los grupos son una partición de los datos, así que
    la suma es exacta y se evita una segunda consulta.
    """
    def armar(base):
        datos = {"pedidas": base["pedidas"],
                 "autorizadas": base["autorizadas"],
                 "entregadas": base["entregadas"]}
        if tipo == "autorizaciones":
            datos["diferencia"] = datos["pedidas"] - datos["autorizadas"]
        elif tipo == "entregas":
            datos["diferencia"] = datos["autorizadas"] - datos["entregadas"]
        return {k: datos[k] for k, _ in METRICAS[tipo]}

    resultados = [{"grupo": f["grupo"], **armar(f)} for f in filas]
    suma = {k: sum(f[k] for f in filas)
            for k in ("pedidas", "autorizadas", "entregadas")}
    return resultados, armar(suma)


# --------------------------------------------------------------------------
# API pública del servicio
# --------------------------------------------------------------------------

def obtener_resumen(actor, tipo, args):
    """Punto de entrada único para los tres resúmenes.

    Args:
        actor: usuario autenticado (``User``).
        tipo: ``"pedidos"``, ``"autorizaciones"`` o ``"entregas"``.
        args: parámetros de query (``request.args``).

    Orden de las operaciones: primero permiso, luego validación de entrada,
    luego alcance por sector. Así un usuario sin permiso nunca recibe
    información sobre la validez de los parámetros.

    Raises:
        ResumenPermisoError: sin permiso o jefe sin sector.
        ResumenError: parámetros inválidos.
    """
    _verificar_permiso(actor, tipo)
    filtros = _aplicar_alcance(actor, _parsear_filtros(args))
    resultados, totales = _dar_forma(tipo, _consultar(filtros))
    return {
        "resumen": tipo,
        "filtros": filtros.como_dict(),  # los efectivos, ya con el alcance
        "totales": totales,
        "resultados": resultados,
    }


def opciones_filtros(actor):
    """Catálogos para los selectores del formulario de la vista web.

    Un Jefe de Servicio no recibe la lista de sectores: su filtro está
    fijado y no debe enterarse de los demás sectores.
    """
    def listar(modelo):
        return db.session.scalars(
            db.select(modelo).order_by(modelo.nombre)).all()

    return {
        "sectores": [] if _es_jefe_de_servicio(actor) else Sector.all_active(),
        "tipos_comida": listar(FoodType),
        "tipos_menu": listar(MenuType),
        "es_jefe": _es_jefe_de_servicio(actor),
    }

def obtener_resumen_entregas_diarias(actor, args):
    """Resumen autorizado vs. entregado por comida y tipo de menú.

    Para este endpoint se permite el acceso a Sector Comedor y
    Servicio de Alimentación. Si no se indica fecha, se usa el día
    actual. El sector y el tipo de comida son filtros opcionales.
    """
    roles_permitidos = {
        ROL_ALIMENTACION,
        ROL_COMEDOR,
        ROL_ADMINISTRADOR
    }

    if (
        actor is None
        or not actor.has_permission(PERMISO_RESUMEN)
        or _rol_nombre(actor) not in roles_permitidos
    ):
        raise ResumenPermisoError(
            "No tiene permiso para ver el resumen de entregas."
        )

    fecha = _parsear_fecha(args, "fecha") or date.today()
    sector_id = _parsear_entero(args, "sector_id")
    tipo_comida_id = _parsear_entero(args, "tipo_comida_id")

    filtros = Filtros(
        desde=fecha,
        hasta=fecha,
        sector_id=sector_id,
        tipo_comida_id=tipo_comida_id,
        agrupar=("comida", "tipo_menu"),
    )

    resultados, totales = _dar_forma(
        "entregas",
        _consultar(filtros),
    )

    return {
        "resumen": "entregas",
        "filtros": filtros.como_dict(),
        "totales": totales,
        "resultados": resultados,
    }