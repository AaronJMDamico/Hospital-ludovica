/** Utilidades puras para calcular y presentar fechas locales de pedidos. */

const ZONA_HORARIA_NEGOCIO = 'America/Argentina/Buenos_Aires'
const FORMATO_FECHA_HORA_NEGOCIO = new Intl.DateTimeFormat('en-US', {
  timeZone: ZONA_HORARIA_NEGOCIO,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
})

/** Devuelve los componentes de un instante expresados en la zona de negocio.
 *
 * @param {Date} instante Instante absoluto que se quiere convertir.
 * @returns {object|null} Componentes numéricos o null si el instante no es válido.
 */
function componentesEnZonaNegocio(instante) {
  if (!(instante instanceof Date) || Number.isNaN(instante.getTime())) return null
  const partes = Object.fromEntries(
    FORMATO_FECHA_HORA_NEGOCIO.formatToParts(instante)
      .filter(({ type }) => type !== 'literal')
      .map(({ type, value }) => [type, Number(value)]),
  )
  return {
    anio: partes.year,
    mes: partes.month,
    dia: partes.day,
    hora: partes.hour,
    minuto: partes.minute,
    segundo: partes.second,
  }
}

/** Suma días a una fecha de calendario sin depender de la zona del navegador.
 *
 * @param {string} valor Fecha AAAA-MM-DD.
 * @param {number} cantidad Días a sumar o restar.
 * @returns {string} Fecha resultante AAAA-MM-DD o cadena vacía si no es válida.
 */
function sumarDiasIso(valor, cantidad) {
  const fecha = crearFechaLocal(valor)
  if (!fecha) return ''
  const resultado = new Date(Date.UTC(fecha.getFullYear(), fecha.getMonth(), fecha.getDate() + cantidad))
  const dosDigitos = (parte) => String(parte).padStart(2, '0')
  return `${resultado.getUTCFullYear()}-${dosDigitos(resultado.getUTCMonth() + 1)}-${dosDigitos(resultado.getUTCDate())}`
}

/** Convierte una fecha y hora de pared de Buenos Aires a un instante absoluto.
 *
 * @param {string} fecha Fecha AAAA-MM-DD.
 * @param {number} hora Hora local de negocio.
 * @param {number} minuto Minuto local de negocio.
 * @returns {Date|null} Instante correspondiente o null si los datos son inválidos.
 */
function instanteDesdeFechaHoraNegocio(fecha, hora, minuto) {
  const coincidencia = /^(\d{4})-(\d{2})-(\d{2})$/.exec(fecha ?? '')
  if (!coincidencia || hora > 23 || minuto > 59) return null
  const [, anio, mes, dia] = coincidencia.map(Number)
  const objetivo = Date.UTC(anio, mes - 1, dia, hora, minuto)
  let instante = new Date(objetivo)

  for (let intento = 0; intento < 3; intento += 1) {
    const partes = componentesEnZonaNegocio(instante)
    if (!partes) return null
    const representadoComoUtc = Date.UTC(
      partes.anio,
      partes.mes - 1,
      partes.dia,
      partes.hora,
      partes.minuto,
      partes.segundo,
    )
    instante = new Date(objetivo - (representadoComoUtc - instante.getTime()))
  }

  const final = componentesEnZonaNegocio(instante)
  if (
    !final || final.anio !== anio || final.mes !== mes || final.dia !== dia ||
    final.hora !== hora || final.minuto !== minuto
  ) return null
  return instante
}

/** Convierte una fecha ISO a una fecha local sin interpretarla como UTC.
 *
 * @param {string} valor Fecha con formato AAAA-MM-DD.
 * @returns {Date|null} Fecha local válida o null.
 */
export function crearFechaLocal(valor) {
  if (typeof valor !== 'string') return null
  const partes = /^(\d{4})-(\d{2})-(\d{2})$/.exec(valor)
  if (!partes) return null

  const [, anio, mes, dia] = partes.map(Number)
  const fecha = new Date(anio, mes - 1, dia)
  if (
    fecha.getFullYear() !== anio ||
    fecha.getMonth() !== mes - 1 ||
    fecha.getDate() !== dia
  ) {
    return null
  }
  return fecha
}

/** Serializa una fecha usando sus componentes del calendario local.
 *
 * @param {Date} fecha Fecha a serializar.
 * @returns {string} Fecha en formato AAAA-MM-DD o cadena vacía si es inválida.
 */
export function fechaLocalAApi(fecha) {
  if (!(fecha instanceof Date) || Number.isNaN(fecha.getTime())) return ''
  const dosDigitos = (valor) => String(valor).padStart(2, '0')
  return `${fecha.getFullYear()}-${dosDigitos(fecha.getMonth() + 1)}-${dosDigitos(fecha.getDate())}`
}

/** Presenta una fecha ISO en formato día/mes/año local.
 *
 * @param {string} valor Fecha con formato AAAA-MM-DD.
 * @returns {string} Fecha en formato dd/mm/aaaa.
 */
export function formatearFecha(valor) {
  const fecha = crearFechaLocal(valor)
  if (!fecha) return ''
  const dosDigitos = (parte) => String(parte).padStart(2, '0')
  return `${dosDigitos(fecha.getDate())}/${dosDigitos(fecha.getMonth() + 1)}/${fecha.getFullYear()}`
}

/** Devuelve el nombre corto del día de la semana para una fecha ISO.
 *
 * @param {string} valor Fecha con formato AAAA-MM-DD.
 * @returns {string} Día abreviado en español o cadena vacía si es inválida.
 */
export function obtenerDiaSemanaCorto(valor) {
  const fecha = crearFechaLocal(valor)
  if (!fecha) return ''
  return new Intl.DateTimeFormat('es-AR', { weekday: 'short' })
    .format(fecha)
    .replace(/\.$/, '')
}

/** Presenta una fecha y hora ISO 8601 en la zona horaria de negocio.
 *
 * Admite marcas de tiempo con segundos fraccionarios de más de tres dígitos,
 * como las que devuelve la API, y las recorta antes de interpretarlas.
 *
 * @param {string} valor Fecha ISO 8601, por ejemplo ``2026-11-14T01:59:23.332120Z``.
 * @returns {string} Fecha en formato dd/mm/aaaa HH:MM o cadena vacía si es inválida.
 */
export function formatearFechaHora(valor) {
  if (typeof valor !== 'string' || !valor) return ''
  const fecha = new Date(valor.replace(/(\.\d{3})\d+/, '$1'))
  const partes = componentesEnZonaNegocio(fecha)
  if (!partes) return ''
  const dosDigitos = (parte) => String(parte).padStart(2, '0')
  return `${dosDigitos(partes.dia)}/${dosDigitos(partes.mes)}/${partes.anio} ${dosDigitos(partes.hora)}:${dosDigitos(partes.minuto)}`
}

/** Suma días del calendario local sin convertir la fecha a UTC.
 *
 * @param {Date} fecha Fecha de partida.
 * @param {number} cantidad Cantidad de días que se suma.
 * @returns {Date} Nueva fecha local.
 */
export function sumarDias(fecha, cantidad) {
  const resultado = new Date(fecha.getFullYear(), fecha.getMonth(), fecha.getDate())
  resultado.setDate(resultado.getDate() + cantidad)
  return resultado
}

/** Devuelve el instante límite del día anterior en la zona de Buenos Aires.
 *
 * @param {string} fechaPedido Fecha del pedido en formato AAAA-MM-DD.
 * @param {string} horarioCorte Hora límite en formato HH:MM.
 * @returns {Date|null} Instante límite inclusivo o null si los datos no son válidos.
 */
export function obtenerLimiteCorte(fechaPedido, horarioCorte) {
  if (!crearFechaLocal(fechaPedido)) return null
  const partesHora = /^(\d{2}):(\d{2})$/.exec(horarioCorte ?? '')
  if (!partesHora) return null
  const hora = Number(partesHora[1])
  const minuto = Number(partesHora[2])
  if (hora > 23 || minuto > 59) return null
  return instanteDesdeFechaHoraNegocio(sumarDiasIso(fechaPedido, -1), hora, minuto)
}

/** Evalúa si un pedido confirmado todavía puede modificarse o eliminarse.
 *
 * @param {{estado?: string, fecha_pedido?: string}|null} pedido Pedido a evaluar.
 * @param {Date} [ahora=new Date()] Instante local usado para la evaluación.
 * @param {string|null} horarioCorte Hora límite configurada en formato HH:MM.
 * @returns {{permitido: boolean, motivo: null|'estado'|'corte', limite: Date|null}} Resultado y límite inclusivo.
 */
export function evaluarModificacionPedido(pedido, ahora = new Date(), horarioCorte) {
  if (pedido?.estado !== 'Confirmado') {
    return { permitido: false, motivo: 'estado', limite: null }
  }
  if (!horarioCorte) return { permitido: true, motivo: null, limite: null }

  const limite = obtenerLimiteCorte(pedido?.fecha_pedido, horarioCorte)
  if (!limite || !(ahora instanceof Date) || Number.isNaN(ahora.getTime())) {
    return { permitido: true, motivo: null, limite }
  }
  if (ahora > limite) return { permitido: false, motivo: 'corte', limite }
  return { permitido: true, motivo: null, limite }
}

/** Determina si una fecha futura sigue dentro de su horario de corte.
 *
 * @param {string} fechaPedido Fecha del pedido en formato AAAA-MM-DD.
 * @param {string} horarioCorte Hora límite del día anterior en formato HH:MM.
 * @param {Date} [ahora=new Date()] Hora local usada para evaluar la fecha.
 * @returns {boolean} True si la fecha no es hoy ni pasada y el límite no venció.
 */
export function fechaDisponible(fechaPedido, horarioCorte, ahora = new Date()) {
  if (!crearFechaLocal(fechaPedido)) return false
  const hoy = componentesEnZonaNegocio(ahora)
  if (!hoy) return false
  const fechaHoy = `${hoy.anio}-${String(hoy.mes).padStart(2, '0')}-${String(hoy.dia).padStart(2, '0')}`
  if (fechaPedido <= fechaHoy) return false
  const limite = obtenerLimiteCorte(fechaPedido, horarioCorte)
  return Boolean(limite && ahora <= limite)
}

/** Calcula la primera fecha que puede seleccionarse según el corte actual.
 *
 * @param {string} horarioCorte Hora límite del día anterior en formato HH:MM.
 * @param {Date} [ahora=new Date()] Hora local usada para evaluar la fecha.
 * @returns {string} Primera fecha disponible en formato AAAA-MM-DD o cadena vacía.
 */
export function obtenerPrimeraFechaDisponible(horarioCorte, ahora = new Date()) {
  const hoy = componentesEnZonaNegocio(ahora)
  if (!hoy) return ''
  const fechaHoy = `${hoy.anio}-${String(hoy.mes).padStart(2, '0')}-${String(hoy.dia).padStart(2, '0')}`
  const fechaManana = sumarDiasIso(fechaHoy, 1)
  const limiteHoy = obtenerLimiteCorte(fechaManana, horarioCorte)
  if (!limiteHoy) return ''

  return ahora <= limiteHoy ? fechaManana : sumarDiasIso(fechaHoy, 2)
}

/** Calcula el rango inclusivo de una carga diaria, semanal o mensual.
 *
 * @param {string} inicio Fecha inicial en formato AAAA-MM-DD.
 * @param {'diaria'|'semanal'|'mensual'} periodicidad Tipo de período elegido.
 * @returns {string[]} Fechas del período en formato AAAA-MM-DD.
 */
export function generarFechasPeriodo(inicio, periodicidad) {
  const fechaInicio = crearFechaLocal(inicio)
  if (!fechaInicio) return []

  let fechaFin = fechaInicio
  if (periodicidad === 'semanal') {
    fechaFin = sumarDias(fechaInicio, 6)
  } else if (periodicidad === 'mensual') {
    const anio = fechaInicio.getFullYear()
    const mesSiguiente = fechaInicio.getMonth() + 1
    const ultimoDiaMesSiguiente = new Date(anio, mesSiguiente + 1, 0).getDate()
    const diaObjetivo = Math.min(fechaInicio.getDate(), ultimoDiaMesSiguiente)
    const mismoDiaMesSiguiente = new Date(anio, mesSiguiente, diaObjetivo)
    fechaFin = sumarDias(mismoDiaMesSiguiente, -1)
  }

  const fechas = []
  for (
    let fecha = fechaInicio;
    fecha <= fechaFin && fechas.length < 31;
    fecha = sumarDias(fecha, 1)
  ) {
    fechas.push(fechaLocalAApi(fecha))
  }
  return fechas
}

/** Indica si una fecha local corresponde a sábado o domingo.
 *
 * @param {string} valor Fecha con formato AAAA-MM-DD.
 * @returns {boolean} True para sábado o domingo.
 */
export function esFinDeSemana(valor) {
  const fecha = crearFechaLocal(valor)
  return Boolean(fecha && (fecha.getDay() === 0 || fecha.getDay() === 6))
}
