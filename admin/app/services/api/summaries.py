"""Servicio de resúmenes, consultas y exportaciones de comidas.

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
import csv
import io

from datetime import date

from app.database.models.catalogues import FoodType, MenuType
from app.database.models.request import (
    AGRUPAMIENTOS, SIN_CONDICION, TEMPORALES, RequestDetail,
)
from app.database.models.sector import Sector
from app.utils.business_time import fecha_actual_del_negocio
from dataclasses import asdict, dataclass, replace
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
# tabla aplica la restricción exclusiva del módulo de reportes.
# Se exige AMBAS cosas (permiso + rol): así, aunque el seed le asigne
# ``resumen_index`` a otro rol (hoy también lo tiene "Sector Comedor"),
# ese rol no accede a datos que la consigna no le concede.
ROLES_POR_RESUMEN = {
    "pedidos": {ROL_ALIMENTACION},
    "autorizaciones": {ROL_ALIMENTACION},
    "entregas": {ROL_ALIMENTACION},
}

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

AGRUPAMIENTOS_REPORTE = {
    "sector": "sector",
    "menu": "tipo_menu",
    "comida": "comida",
    "temporal": "dia",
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
    condicion: str = "todas"
    estado: str | None = None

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
    ``tipo_comida`` se normaliza a ``comida`` como alias compatible.
    Se conserva el orden pedido porque define el orden de las columnas.
    """
    pedidos = []
    for valor in args.getlist("agrupar"):
        pedidos += [p.strip().lower() for p in valor.split(",") if p.strip()]

    pedidos = ["comida" if pedido == "tipo_comida" else pedido for pedido in pedidos]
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
    desde = _parsear_fecha(args, "fecha_inicio") or _parsear_fecha(args, "desde")
    hasta = _parsear_fecha(args, "fecha_fin") or _parsear_fecha(args, "hasta")
    condicion = (args.get("condicion") or "todas").strip().lower()
    if condicion not in {"regular", "excepcion", "todas"}:
        raise ResumenError("'condicion' debe ser regular, excepcion o todas.")
    estado = (args.get("estado") or "").strip().capitalize() or None
    if estado is not None and estado not in {"Confirmado", "Autorizado", "Rechazado"}:
        raise ResumenError(
            "'estado' debe ser Confirmado, Autorizado o Rechazado."
        )
    filtros = Filtros(
        desde=desde,
        hasta=hasta,
        sector_id=_parsear_entero(args, "sector_id"),
        tipo_comida_id=_parsear_entero(args, "tipo_comida_id"),
        tipo_menu_id=_parsear_entero(args, "tipo_menu_id"),
        agrupar=_parsear_agrupar(args),
        condicion=condicion,
        estado=estado,
    )
    if filtros.desde and filtros.hasta and filtros.desde > filtros.hasta:
        raise ResumenError("'desde' no puede ser posterior a 'hasta'.")
    return filtros


# --------------------------------------------------------------------------
# Permisos y alcance
# --------------------------------------------------------------------------

def _es_jefe_de_servicio(actor) -> bool:
    """Indica si el usuario tiene el rol Jefe de Servicio."""
    return _rol_nombre(actor) == ROL_JEFE_SERVICIO


def _rol_nombre(actor):
    """Devuelve el nombre del rol del usuario o cadena vacía."""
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



def _consultar(
    filtros: Filtros,
    *,
    residentes: bool = False,
) -> list[dict]:
    """Traduce los filtros validados a la consulta del modelo."""
    sector_residentes = Sector.find_by_name("Residentes")
    if sector_residentes is None:
        raise ResumenError("No existe el sector Residentes.")
    sector_ids = {sector_residentes.id} if residentes else None
    tipo_comida_id = filtros.tipo_comida_id
    if residentes:
        almuerzo = FoodType.por_nombre("Almuerzo")
        if almuerzo is None:
            raise ResumenError("No existe el tipo de comida Almuerzo.")
        if tipo_comida_id is not None and tipo_comida_id != almuerzo.id:
            sector_ids = set()
        else:
            tipo_comida_id = almuerzo.id
    return RequestDetail.resumen(
        desde=filtros.desde,
        hasta=filtros.hasta,
        sector_id=filtros.sector_id,
        tipo_comida_id=tipo_comida_id,
        tipo_menu_id=filtros.tipo_menu_id,
        agrupar=filtros.agrupar,
        condicion=filtros.condicion,
        estado=filtros.estado,
        sector_ids=sector_ids,
    )

def _serializar_grupo(grupo: dict) -> dict:
    """Las fechas se pasan a ISO para el JSON; el resto queda igual."""
    return {k: v.isoformat() if isinstance(v, date) else v
            for k, v in grupo.items()}

def _dar_forma(tipo, filas):
    """Deja en cada fila solo las columnas del resumen pedido y calcula
    la diferencia (``pedidas - autorizadas`` o ``autorizadas - entregadas``).

    Devuelve ``(resultados, totales)``. Los totales se suman en Python a
    partir de las filas: los grupos son una partición de los datos, así que
    la suma es exacta y se evita una segunda consulta.
    """
    def armar(base):
        """Calcula las métricas del resumen solicitado a partir de los conteos base."""
        datos = {"pedidas": base["pedidas"],
                 "autorizadas": base["autorizadas"],
                 "entregadas": base["entregadas"]}
        if tipo == "autorizaciones":
            datos["diferencia"] = datos["pedidas"] - datos["autorizadas"]
        elif tipo == "entregas":
            datos["diferencia"] = datos["autorizadas"] - datos["entregadas"]
        return {k: datos[k] for k, _ in METRICAS[tipo]}

    resultados = [{"grupo": _serializar_grupo(f["grupo"]), **armar(f)} for f in filas]
    suma = {k: sum(f[k] for f in filas)
            for k in ("pedidas", "autorizadas", "entregadas")}
    return resultados, armar(suma)


def _dar_graficos_circuito(filtros):
    """Construye las series agregadas del circuito para el tablero.

    Args:
        filtros: Filtros validados y con el alcance efectivo aplicado.

    Returns:
        Diccionario con series por sector, menú, tipo de comida y período,
        con las tres métricas del circuito y sin datos nominales.
    """
    periodo = next(
        (agrupamiento for agrupamiento in filtros.agrupar if agrupamiento in TEMPORALES),
        "dia",
    )
    graficos = {}
    for clave, agrupamiento in AGRUPAMIENTOS_REPORTE.items():
        if clave == "temporal":
            agrupamiento = periodo
        if clave == "sector" and filtros.condicion == "todas":
            combinadas = {}
            for condicion in ("regular", "excepcion"):
                filas_condicion = _consultar(replace(
                    filtros,
                    agrupar=("sector",),
                    condicion=condicion,
                ))
                for fila in filas_condicion:
                    nombre = fila["grupo"]["sector"]["nombre"]
                    acumulada = combinadas.setdefault(nombre, {
                        "grupo": {"sector": fila["grupo"]["sector"]},
                        "pedidas": 0,
                        "autorizadas": 0,
                        "entregadas": 0,
                    })
                    for metrica in ("pedidas", "autorizadas", "entregadas"):
                        acumulada[metrica] += fila[metrica]
            filas_residentes = _consultar(
                replace(
                    filtros,
                    agrupar=("sector",),
                    condicion=SIN_CONDICION,
                ),
                residentes=True,
            )
            for fila in filas_residentes:
                nombre = fila["grupo"]["sector"]["nombre"]
                acumulada = combinadas.setdefault(nombre, {
                    "grupo": {"sector": fila["grupo"]["sector"]},
                    "pedidas": 0,
                    "autorizadas": 0,
                    "entregadas": 0,
                })
                for metrica in ("pedidas", "autorizadas", "entregadas"):
                    acumulada[metrica] += fila[metrica]
            filas = list(combinadas.values())
        else:
            filas = _consultar(replace(filtros, agrupar=(agrupamiento,)))
        graficos[clave] = [
            {
                "grupo": _serializar_grupo(fila["grupo"]),
                "pedidas": fila["pedidas"],
                "autorizadas": fila["autorizadas"],
                "entregadas": fila["entregadas"],
            }
            for fila in filas
        ]
    return graficos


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
    resultados, totales = _dar_forma(
        tipo, _consultar(filtros)
    )
    respuesta = {
        "resumen": tipo,
        "filtros": filtros.como_dict(),  # los efectivos, ya con el alcance
        "totales": totales,
        "resultados": resultados,
        "graficos": _dar_graficos_circuito(filtros),
    }
    if filtros.condicion == "todas":
        desglose = {}
        # Los almuerzos de residentes generados por Alimentación no tienen
        # condición: se informan aparte de Regular y Excepción.
        partes = (
            ("regular", "regular"),
            ("excepcion", "excepcion"),
            ("residentes", SIN_CONDICION),
        )
        for clave, condicion in partes:
            filas, total = _dar_forma(
                tipo,
                _consultar(
                    replace(filtros, condicion=condicion),
                    residentes=clave == "residentes",
                ),
            )
            desglose[clave] = {"totales": total, "resultados": filas}
        desglose["general"] = {"totales": totales, "resultados": resultados}
        respuesta["totales_por_condicion"] = desglose
    return respuesta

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

    fecha = _parsear_fecha(args, "fecha") or fecha_actual_del_negocio()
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


def exportar_resumen_csv(datos: dict) -> str:
    """Genera el CSV de un resumen ya calculado.

    Args:
        datos: Respuesta estructurada producida por ``obtener_resumen``.

    Returns:
        Contenido CSV con los grupos, métricas y condiciones del resumen.
    """
    salida = io.StringIO(newline="")
    writer = csv.writer(salida)
    metricas = list(datos["totales"])
    bloques = datos.get("totales_por_condicion")
    if bloques:
        grupos = [
            (condicion, fila)
            for condicion, bloque in bloques.items()
            if condicion != "general"
            for fila in bloque["resultados"]
        ]
    else:
        grupos = [("", fila) for fila in datos["resultados"]]
    nombres_grupo = sorted({
        clave for _, fila in grupos for clave in fila["grupo"]
    })
    writer.writerow(["condicion"] + nombres_grupo + metricas)
    for condicion, fila in grupos:
        writer.writerow(
            [condicion]
            + [
                valor["nombre"] if isinstance(valor := fila["grupo"].get(clave, ""), dict)
                else valor
                for clave in nombres_grupo
            ]
            + [fila.get(clave, "") for clave in metricas]
        )
    return salida.getvalue()

def opciones_filtros(actor):
    """Devuelve las listas de opciones disponibles para los filtros de resúmenes."""
    es_jefe = _es_jefe_de_servicio(actor)
    return {
        "sectores": [] if es_jefe else Sector.all_active(),
        "tipos_comida": FoodType.listar(),
        "tipos_menu": MenuType.listar(),
        "es_jefe": es_jefe,
    }
