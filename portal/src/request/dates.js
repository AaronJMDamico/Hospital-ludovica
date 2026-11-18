/** Utilidades puras para calcular y presentar fechas locales de pedidos. */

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

/** Presenta una fecha y hora ISO 8601 en el huso horario local del navegador.
 *
 * Admite marcas de tiempo con segundos fraccionarios de más de tres dígitos,
 * como las que devuelve la API, y las recorta antes de interpretarlas.
 *
 * @param {string} valor Fecha ISO 8601, por ejemplo ``2026-11-14T01:59:23.332120Z``.
 * @returns {string} Fecha local en formato dd/mm/aaaa HH:MM o cadena vacía si es inválida.
 */
export function formatearFechaHora(valor) {
  if (typeof valor !== 'string' || !valor) return ''
  const fecha = new Date(valor.replace(/(\.\d{3})\d+/, '$1'))
  if (Number.isNaN(fecha.getTime())) return ''

  const dosDigitos = (parte) => String(parte).padStart(2, '0')
  return `${formatearFecha(fechaLocalAApi(fecha))} ${dosDigitos(fecha.getHours())}:${dosDigitos(fecha.getMinutes())}`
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

/** Devuelve el límite de corte local del día anterior a la fecha del pedido.
 *
 * @param {string} fechaPedido Fecha del pedido en formato AAAA-MM-DD.
 * @param {string} horarioCorte Hora límite en formato HH:MM.
 * @returns {Date|null} Instante límite local, inclusive, o null si los datos no son válidos.
 */
export function obtenerLimiteCorte(fechaPedido, horarioCorte) {
  const fecha = crearFechaLocal(fechaPedido)
  const partesHora = /^(\d{2}):(\d{2})$/.exec(horarioCorte ?? '')
  if (!fecha || !partesHora) return null
  const hora = Number(partesHora[1])
  const minuto = Number(partesHora[2])
  if (hora > 23 || minuto > 59) return null

  const diaAnterior = sumarDias(fecha, -1)
  return new Date(
    diaAnterior.getFullYear(),
    diaAnterior.getMonth(),
    diaAnterior.getDate(),
    hora,
    minuto,
  )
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
  const fecha = crearFechaLocal(fechaPedido)
  if (!fecha || !(ahora instanceof Date) || Number.isNaN(ahora.getTime())) return false

  const hoy = new Date(ahora.getFullYear(), ahora.getMonth(), ahora.getDate())
  if (fecha <= hoy) return false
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
  if (!(ahora instanceof Date) || Number.isNaN(ahora.getTime())) return ''
  const hoy = new Date(ahora.getFullYear(), ahora.getMonth(), ahora.getDate())
  const limiteHoy = obtenerLimiteCorte(fechaLocalAApi(sumarDias(hoy, 1)), horarioCorte)
  if (!limiteHoy) return ''

  const primera = ahora <= limiteHoy ? sumarDias(hoy, 1) : sumarDias(hoy, 2)
  return fechaLocalAApi(primera)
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
