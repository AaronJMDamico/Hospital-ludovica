import { COMIDAS_PEDIDO } from './constants'

/**
 * Estima condiciones y totales en el orden de incorporación del store.
 *
 * @param {object[]} solicitudesOrdenadas Solicitudes ordenadas por el store.
 * @param {Record<string, number>} cuposPorComida Cupo vigente por comida.
 * @param {object[]} tiposMenu Catálogo recibido de la API, si está disponible.
 * @returns {{solicitudes: object[], porClave: Record<string, object>, porComida: object[], matriz: object[]}} Resultado estimado para la vista.
 */
export function calcularEstimacion(solicitudesOrdenadas, cuposPorComida, tiposMenu = []) {
  const nombresMenu = [
    ...new Set([
      ...tiposMenu.map((tipo) => tipo.nombre).filter(Boolean),
      ...solicitudesOrdenadas
        .map((solicitud) => solicitud.persona?.tipo_menu?.nombre)
        .filter(Boolean),
    ]),
  ]
  const claveMenu = (nombre) =>
    String(nombre ?? '')
      .trim()
      .toLocaleLowerCase('es-AR')
  const cantidades = Object.fromEntries(
    COMIDAS_PEDIDO.map((comida) => [
      comida,
      Object.fromEntries(nombresMenu.map((nombre) => [claveMenu(nombre), 0])),
    ]),
  )
  const capacidadPorComida = Object.fromEntries(
    COMIDAS_PEDIDO.map((comida) => [comida, Math.max(0, Number(cuposPorComida?.[comida]) || 0)]),
  )
  const regularesAsignadas = Object.fromEntries(COMIDAS_PEDIDO.map((comida) => [comida, 0]))
  const porClave = {}
  const estimaciones = solicitudesOrdenadas.map((solicitud) => {
    const capacidad = capacidadPorComida[solicitud.comida] ?? 0
    const regular = regularesAsignadas[solicitud.comida] < capacidad
    const condicion = regular ? 'Regular' : 'Excepción'
    const menu = solicitud.persona?.tipo_menu?.nombre ?? ''
    const clave = claveMenu(menu)
    if (regular) regularesAsignadas[solicitud.comida] += 1
    if (cantidades[solicitud.comida] && clave in cantidades[solicitud.comida]) {
      cantidades[solicitud.comida][clave] += 1
    }
    const estimacion = { ...solicitud, tipoMenu: menu, condicion }
    porClave[`${solicitud.persona?.id}:${solicitud.comida}`] = estimacion
    return estimacion
  })

  const porComida = COMIDAS_PEDIDO.map((comida) => {
    const solicitadas = estimaciones.filter((solicitud) => solicitud.comida === comida).length
    const cupo = capacidadPorComida[comida]
    const regulares = Math.min(cupo, solicitadas)
    const excepciones = solicitadas - regulares
    return {
      comida,
      cupo,
      solicitadas,
      regulares,
      excepciones,
      cupoRestante: Math.max(0, cupo - solicitadas),
      porcentajeUso: cupo > 0 ? Math.min(100, (solicitadas / cupo) * 100) : 0,
      porTipoMenu: nombresMenu.map((nombre) => ({
        nombre,
        cantidad: cantidades[comida][claveMenu(nombre)] ?? 0,
      })),
    }
  })

  return {
    solicitudes: estimaciones,
    porClave,
    porComida,
    matriz: porComida.map(({ comida, porTipoMenu }) => ({ comida, porTipoMenu })),
    tiposMenu: nombresMenu,
  }
}

/**
 * Normaliza el resultado definitivo usando únicamente los pedidos devueltos por la API.
 *
 * @param {{items?: object[], total?: number}|null} respuesta Respuesta exitosa de POST /api/requests.
 * @returns {{total: number, pedidos: object[]}|null} Filas listas para presentar o null.
 */
export function prepararResultadoDefinitivo(respuesta) {
  if (!respuesta) return null
  const pedidos = (respuesta.items ?? []).map((pedido) => {
    const solicitudes = pedido.items ?? []
    const porComida = COMIDAS_PEDIDO.map((comida) => {
      const items = solicitudes.filter((solicitud) => solicitud.tipo_comida?.nombre === comida)
      return {
        comida,
        solicitadas: items.length,
        regulares: items.filter((solicitud) => solicitud.condicion === 'Regular').length,
        excepciones: items.filter((solicitud) => solicitud.condicion === 'Excepcion').length,
      }
    })
    return { ...pedido, porComida }
  })
  return { total: respuesta.total ?? pedidos.length, pedidos }
}
