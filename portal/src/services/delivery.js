/**
 * Servicio de acceso a la API y lógica de dominio para el módulo de entregas (Modo Kiosco).
 *
 * Centraliza las consultas a ``/api/health``, ``/api/sectors`` y ``/api/authorized-meals``,
 * la determinación automática de la comida en curso según los horarios configurados y el
 * agrupamiento nominal de comidas autorizadas por persona.
 */

import { http } from './httpClient'

/**
 * Catálogo canónico de las cuatro comidas diarias del hospital.
 * Sus identificadores coinciden con el orden en que ``seeds.py`` inicializa ``FoodType``.
 */
export const TIPOS_COMIDA_KIOSCO = Object.freeze([
  { id: 1, clave: 'desayuno', nombre: 'Desayuno', inicioDefault: '07:00', finDefault: '10:00' },
  { id: 2, clave: 'almuerzo', nombre: 'Almuerzo', inicioDefault: '12:00', finDefault: '15:00' },
  { id: 3, clave: 'merienda', nombre: 'Merienda', inicioDefault: '15:00', finDefault: '18:00' },
  { id: 4, clave: 'cena', nombre: 'Cena', inicioDefault: '19:00', finDefault: '22:00' },
])

/**
 * Formatea una fecha local en formato ISO ``AAAA-MM-DD`` para enviar a la API.
 *
 * @param {Date} [fecha=new Date()] Instancia de fecha a formatear.
 * @returns {string} Fecha en formato ``AAAA-MM-DD``.
 */
export function formatearFechaIsoLocal(fecha = new Date()) {
  const anio = fecha.getFullYear()
  const mes = String(fecha.getMonth() + 1).padStart(2, '0')
  const dia = String(fecha.getDate()).padStart(2, '0')
  return `${anio}-${mes}-${dia}`
}

/**
 * Formatea una fecha ``AAAA-MM-DD`` o ``Date`` al formato visual ``dd/mm/aaaa`` exigido por la consigna.
 *
 * @param {string|Date} valor Fecha ISO o instancia ``Date``.
 * @returns {string} Fecha en formato ``dd/mm/aaaa``.
 */
export function formatearFechaVisual(valor = new Date()) {
  if (valor instanceof Date) {
    const dia = String(valor.getDate()).padStart(2, '0')
    const mes = String(valor.getMonth() + 1).padStart(2, '0')
    const anio = valor.getFullYear()
    return `${dia}/${mes}/${anio}`
  }
  const texto = String(valor ?? '').trim()
  const coincidencia = /^(\d{4})-(\d{2})-(\d{2})$/.exec(texto)
  if (!coincidencia) return texto
  const [, anio, mes, dia] = coincidencia
  return `${dia}/${mes}/${anio}`
}

/**
 * Convierte una hora en formato ``HH:MM`` a minutos transcurridos desde medianoche.
 *
 * @param {string} horaTexto Hora en formato ``HH:MM``.
 * @returns {number|null} Total de minutos o ``null`` si el formato no es válido.
 */
function aMinutos(horaTexto) {
  const coincidencia = /^(\d{2}):(\d{2})/.exec(String(horaTexto ?? '').trim())
  if (!coincidencia) return null
  const horas = Number(coincidencia[1])
  const minutos = Number(coincidencia[2])
  if (horas < 0 || horas > 23 || minutos < 0 || minutos > 59) return null
  return horas * 60 + minutos
}

/**
 * Construye el listado de comidas con sus horarios de inicio y fin tomados de la configuración.
 *
 * @param {object|null} horariosConfig Objeto ``horariosComida`` del store o respuesta de ``/api/configuration``.
 * @returns {Array<{id: number, clave: string, nombre: string, inicio: string, fin: string}>}
 */
export function obtenerComidasConHorarios(horariosConfig = null) {
  return TIPOS_COMIDA_KIOSCO.map((comida) => {
    const desdeObjetoAnidado = horariosConfig?.[comida.clave]
    const inicio =
      desdeObjetoAnidado?.inicio ??
      horariosConfig?.[`horario_${comida.clave}_inicio`] ??
      comida.inicioDefault
    const fin =
      desdeObjetoAnidado?.fin ??
      horariosConfig?.[`horario_${comida.clave}_fin`] ??
      comida.finDefault
    return {
      id: comida.id,
      clave: comida.clave,
      nombre: comida.nombre,
      inicio,
      fin,
    }
  })
}

/**
 * Determina cuál es la comida en curso según la hora actual y los horarios configurados.
 *
 * Si la hora actual se encuentra dentro del intervalo ``[inicio, fin]`` de una comida,
 * devuelve esa comida con ``enCurso: true``. Si está fuera de rango (por ejemplo, entre
 * turnos o antes del desayuno), selecciona la próxima comida del día o la última si ya
 * finalizaron todas, indicando ``enCurso: false``.
 *
 * @param {object|null} horariosConfig Configuración de horarios del sistema.
 * @param {Date} [ahora=new Date()] Momento a evaluar.
 * @returns {{ comida: {id: number, clave: string, nombre: string, inicio: string, fin: string}, enCurso: boolean }}
 */
export function determinarComidaActual(horariosConfig = null, ahora = new Date()) {
  const comidas = obtenerComidasConHorarios(horariosConfig)
  const minutosAhora = ahora.getHours() * 60 + ahora.getMinutes()

  for (const comida of comidas) {
    const inicioMin = aMinutos(comida.inicio)
    const finMin = aMinutos(comida.fin)
    if (inicioMin !== null && finMin !== null && minutosAhora >= inicioMin && minutosAhora <= finMin) {
      return { comida, enCurso: true }
    }
  }

  for (const comida of comidas) {
    const inicioMin = aMinutos(comida.inicio)
    if (inicioMin !== null && minutosAhora < inicioMin) {
      return { comida, enCurso: false }
    }
  }

  return { comida: comidas[comidas.length - 1], enCurso: false }
}

/**
 * Verifica el estado de conexión con el backend consultando ``GET /api/health``.
 *
 * @returns {Promise<boolean>} ``true`` si la API responde correctamente.
 * @throws {import('./httpClient').ApiError} Si hay error de red o mantenimiento (503).
 */
export async function verificarSaludApi() {
  const respuesta = await http.get('health', undefined, { auth: false })
  return respuesta?.estado === 'ok'
}

/**
 * Obtiene el listado de sectores activos del hospital para la búsqueda grupal.
 * Excluye sectores sin relevancia o los devuelve ordenados alfabéticamente según la API.
 *
 * @returns {Promise<Array<{id: number, nombre: string, descripcion: string, estado: string}>>}
 */
export async function listarSectoresComedor() {
  const respuesta = await http.get('sectors', { estado: 'activo' })
  return respuesta?.items ?? []
}

/**
 * Consulta todas las páginas de ``GET /api/authorized-meals`` para los filtros indicados,
 * de modo que al buscar una persona o un sector se obtengan sus cuatro comidas del día
 * sin que queden cortadas por el paginado.
 *
 * @param {object} filtros Parámetros de búsqueda.
 * @param {string} [filtros.fecha] Fecha en formato ``AAAA-MM-DD`` (por defecto hoy).
 * @param {string} [filtros.dni] DNI exacto de la persona.
 * @param {string} [filtros.nombre] Nombre o apellido parcial.
 * @param {number|string} [filtros.sector_id] Identificador del sector.
 * @param {number|string} [filtros.tipo_comida_id] Identificador del tipo de comida.
 * @returns {Promise<{ items: Array<object>, total: number, entregadas: number }>}
 */
export async function consultarComidasAutorizadas({
  fecha = formatearFechaIsoLocal(),
  dni,
  nombre,
  sector_id,
  tipo_comida_id,
} = {}) {
  const paramsBase = {
    fecha,
    dni: dni ? String(dni).trim() : undefined,
    nombre: nombre ? String(nombre).trim() : undefined,
    sector_id: sector_id || undefined,
    tipo_comida_id: tipo_comida_id || undefined,
  }

  const primeraPagina = await http.get('authorized-meals', { ...paramsBase, page: 1 })
  const itemsAcumulados = [...(primeraPagina?.items ?? [])]
  const totalPaginas = Number(primeraPagina?.paginas ?? 1)

  for (let pagina = 2; pagina <= totalPaginas && pagina <= 10; pagina += 1) {
    const siguiente = await http.get('authorized-meals', { ...paramsBase, page: pagina })
    if (siguiente?.items?.length) {
      itemsAcumulados.push(...siguiente.items)
    }
  }

  return {
    items: itemsAcumulados,
    total: Number(primeraPagina?.total ?? itemsAcumulados.length),
    entregadas: itemsAcumulados.filter((item) => item.entregada).length,
  }
}

/**
 * Agrupa la lista plana de detalles autorizados devuelta por ``GET /api/authorized-meals``
 * en fichas por persona, consolidando el estado de las 4 comidas del día
 * (``pendiente``, ``entregada`` o ``no_autorizada``).
 *
 * @param {Array<object>} detalles Lista de elementos devueltos por ``/api/authorized-meals``.
 * @returns {Array<{
 *   persona: { id: number, dni: string, nombre: string, apellido: string, nombreCompleto: string },
 *   sector: { id: number, nombre: string },
 *   tipoMenu: { id: number, nombre: string },
 *   comidas: Record<string, {
 *     id: number,
 *     clave: string,
 *     nombre: string,
 *     estado: 'pendiente'|'entregada'|'no_autorizada',
 *     autorizacionDetalleId: number|null,
 *     entregaId: number|null,
 *     tipoMenu: { id: number, nombre: string }|null
 *   }>
 * }>}
 */
export function agruparComidasPorPersona(detalles = []) {
  const mapaPersonas = new Map()

  for (const item of detalles) {
    const personaId = item?.persona?.id
    if (!personaId) continue

    if (!mapaPersonas.has(personaId)) {
      const comidasBase = {}
      for (const tipo of TIPOS_COMIDA_KIOSCO) {
        comidasBase[tipo.clave] = {
          id: tipo.id,
          clave: tipo.clave,
          nombre: tipo.nombre,
          estado: 'no_autorizada',
          autorizacionDetalleId: null,
          entregaId: null,
          tipoMenu: null,
        }
      }

      mapaPersonas.set(personaId, {
        persona: {
          id: item.persona.id,
          dni: item.persona.dni,
          nombre: item.persona.nombre,
          apellido: item.persona.apellido,
          nombreCompleto: `${item.persona.apellido}, ${item.persona.nombre}`,
        },
        sector: item.sector ?? { id: null, nombre: 'Sin sector' },
        tipoMenu: item.tipo_menu ?? { id: null, nombre: 'General' },
        comidas: comidasBase,
      })
    }

    const registro = mapaPersonas.get(personaId)
    const claveComida = String(item?.tipo_comida?.nombre ?? '')
      .trim()
      .toLowerCase()

    if (registro.comidas[claveComida]) {
      registro.comidas[claveComida] = {
        id: item.tipo_comida.id,
        clave: claveComida,
        nombre: item.tipo_comida.nombre,
        estado: item.entregada ? 'entregada' : 'pendiente',
        autorizacionDetalleId: item.autorizacion_detalle_id,
        entregaId: item.entrega_id ?? null,
        tipoMenu: item.tipo_menu ?? registro.tipoMenu,
      }
      if (item.tipo_menu) {
        registro.tipoMenu = item.tipo_menu
      }
    }
  }

  return Array.from(mapaPersonas.values())
}

/**
 * Formatea una fecha/hora ISO 8601 devuelta por la API en hora legible ``HH:MM``.
 *
 * @param {string} fechaHoraIso Cadena ISO 8601 (por ejemplo ``2026-11-10T12:30:00Z``).
 * @returns {string} Hora formateada en ``HH:MM``.
 */
export function formatearHoraIso(fechaHoraIso) {
  if (!fechaHoraIso) return '—'
  const fecha = new Date(fechaHoraIso)
  if (Number.isNaN(fecha.getTime())) {
    const coincidencia = /T(\d{2}:\d{2})/.exec(String(fechaHoraIso))
    return coincidencia ? coincidencia[1] : '—'
  }
  const horas = String(fecha.getHours()).padStart(2, '0')
  const minutos = String(fecha.getMinutes()).padStart(2, '0')
  return `${horas}:${minutos}`
}

/**
 * Registra en una sola operación el retiro de comidas para una o varias personas
 * mediante ``POST /api/deliveries`` (contrato Issue I5 + I18).
 *
 * @param {object} parametros Datos de la entrega a confirmar.
 * @param {Array<number>} parametros.personaIds Lista de IDs de personal a entregar.
 * @param {string} parametros.tipoComida Clave del tipo de comida (``desayuno``, ``almuerzo``, ``merienda`` o ``cena``).
 * @param {number} [parametros.tipoComidaId] ID numérico del tipo de comida (compatibilidad).
 * @param {number} [parametros.tipoMenuId] ID numérico del tipo de menú (compatibilidad).
 * @param {number|{dni: string, nombre: string, apellido: string}|null} [parametros.responsable]
 *   ID de una persona incluida en el retiro o datos de un tercero ``{ dni, nombre, apellido }``.
 * @returns {Promise<object>} Objeto de la entrega creada devuelto por la API (201).
 */
export async function registrarEntregaComedor({
  personaIds,
  tipoComida,
  tipoComidaId,
  tipoMenuId,
  responsable = null,
}) {
  const idsLimpios = Array.from(new Set((personaIds ?? []).map(Number).filter(Boolean)))
  const claveComida = String(tipoComida ?? '').trim().toLowerCase()

  const cuerpo = {
    person_ids: idsLimpios,
    persona_ids: idsLimpios,
    tipo_comida: claveComida,
  }

  if (tipoComidaId) {
    cuerpo.tipo_comida_id = Number(tipoComidaId)
  }
  if (tipoMenuId) {
    cuerpo.tipo_menu_id = Number(tipoMenuId)
  }

  if (responsable !== null && responsable !== undefined) {
    cuerpo.responsable = responsable
    if (typeof responsable === 'number') {
      cuerpo.responsable_id = responsable
    }
  } else if (idsLimpios.length === 1) {
    cuerpo.responsable = idsLimpios[0]
    cuerpo.responsable_id = idsLimpios[0]
  }

  return http.post('deliveries', cuerpo)
}

/**
 * Consulta las entregas registradas en el día actual (``GET /api/deliveries``).
 *
 * @param {object} [filtros] Filtros opcionales de consulta.
 * @param {string} [filtros.fecha=formatearFechaIsoLocal()] Fecha del turno (``AAAA-MM-DD``).
 * @param {number|string} [filtros.tipo_comida_id] ID del tipo de comida para filtrar.
 * @param {number|string} [filtros.sector_id] ID del sector para filtrar.
 * @param {number} [filtros.page=1] Número de página.
 * @returns {Promise<{ items: Array<object>, total: number, pagina: number, paginas: number }>}
 */
export async function listarEntregasDia({
  fecha = formatearFechaIsoLocal(),
  tipo_comida_id,
  sector_id,
  page = 1,
} = {}) {
  const respuesta = await http.get('deliveries', {
    fecha_desde: fecha,
    fecha_hasta: fecha,
    tipo_comida_id: tipo_comida_id || undefined,
    sector_id: sector_id || undefined,
    page,
  })
  return {
    items: respuesta?.items ?? [],
    total: Number(respuesta?.total ?? 0),
    pagina: Number(respuesta?.pagina ?? 1),
    paginas: Number(respuesta?.paginas ?? 1),
  }
}

/**
 * Consulta los totales autorizados vs. entregados del día agrupados por comida y menú
 * mediante ``GET /api/deliveries/summary``.
 *
 * @param {object} [filtros] Filtros opcionales.
 * @param {string} [filtros.fecha=formatearFechaIsoLocal()] Fecha a consultar (``AAAA-MM-DD``).
 * @param {number|string} [filtros.tipo_comida_id] ID del tipo de comida.
 * @param {number|string} [filtros.sector_id] ID del sector.
 * @returns {Promise<{ totales: { autorizadas: number, entregadas: number, diferencia: number }, resultados: Array<object> }>}
 */
export async function consultarResumenEntregasDia({
  fecha = formatearFechaIsoLocal(),
  tipo_comida_id,
  sector_id,
} = {}) {
  const respuesta = await http.get('deliveries/summary', {
    fecha,
    tipo_comida_id: tipo_comida_id || undefined,
    sector_id: sector_id || undefined,
  })
  return {
    totales: respuesta?.totales ?? { autorizadas: 0, entregadas: 0, diferencia: 0 },
    resultados: respuesta?.resultados ?? [],
  }
}
