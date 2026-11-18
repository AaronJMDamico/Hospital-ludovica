/** Utilidades puras para presentar el detalle de un pedido del sector. */
import { COMIDAS_PEDIDO } from './constants'

/** Identifica el bloque de autorización de un pedido todavía sin revisar. */
export const AUTORIZACION_PENDIENTE = 'pendiente'

/** Identifica un pedido rechazado, sin comidas autorizadas que mostrar. */
export const AUTORIZACION_NINGUNA = 'ninguna'

/** Identifica un pedido con el detalle de autorización disponible. */
export const AUTORIZACION_DETALLE = 'detalle'

/** Indica si un identificador de ruta representa un pedido válido.
 *
 * @param {unknown} valor Parámetro recibido desde la ruta.
 * @returns {boolean} True solo para un entero positivo seguro.
 */
export function esIdPedidoValido(valor) {
  if (typeof valor === 'number') {
    return Number.isSafeInteger(valor) && valor > 0
  }
  if (typeof valor !== 'string' || !/^\d+$/.test(valor)) return false
  return Number.isSafeInteger(Number(valor)) && Number(valor) > 0
}

/** Agrupa las solicitudes por comida en el orden canónico y de incorporación.
 *
 * Las comidas sin solicitudes se omiten de la lista, pero el resumen siempre
 * muestra las cuatro para que se lea la estructura completa del pedido.
 *
 * @param {object[]} [items] Ítems devueltos por GET /api/requests/{id}.
 * @returns {{comida: string, solicitudes: object[]}[]} Grupos con al menos una solicitud.
 */
export function agruparItemsPorComida(items = []) {
  const lista = Array.isArray(items) ? items : []
  return COMIDAS_PEDIDO.map((comida) => ({
    comida,
    solicitudes: lista.filter((item) => item?.tipo_comida?.nombre === comida),
  })).filter((grupo) => grupo.solicitudes.length > 0)
}

/** Convierte un valor numérico de la API en una cantidad no negativa.
 *
 * @param {unknown} valor Cantidad recibida o ausente.
 * @returns {number} Cantidad segura para sumar y mostrar.
 */
function cantidad(valor) {
  return Math.max(0, Number(valor) || 0)
}

/** Busca la fila de una comida dentro del resumen del pedido.
 *
 * @param {object[]} filas Filas de ``totales.por_tipo_comida``.
 * @param {string} comida Nombre canónico de la comida.
 * @returns {object} Fila encontrada o un objeto vacío.
 */
function filaDeComida(filas, comida) {
  return filas.find((fila) => fila?.tipo_comida === comida) ?? {}
}

/** Construye el resumen de lo pedido y, cuando corresponde, lo autorizado.
 *
 * En un pedido Confirmado la API puede informar ``autorizadas: 0`` y
 * ``no_autorizadas`` iguales a las solicitadas aunque nadie lo haya revisado.
 * Por eso ese estado nunca usa esos números y se presenta como pendiente.
 * En un pedido Rechazado tampoco se muestran marcas ni cantidades autorizadas.
 *
 * @param {object|null} pedido Pedido devuelto por GET /api/requests/{id}.
 * @returns {object} Filas por comida, totales, modo de autorización y desglose por menú.
 */
export function construirResumenDetalle(pedido) {
  const estado = pedido?.estado ?? ''
  const totales = pedido?.totales ?? {}
  const filasComida = Array.isArray(totales.por_tipo_comida)
    ? totales.por_tipo_comida
    : []
  const filasMenu = Array.isArray(totales.por_tipo_menu) ? totales.por_tipo_menu : []

  const pedidoPorComida = COMIDAS_PEDIDO.map((comida) => {
    const fila = filaDeComida(filasComida, comida)
    return {
      comida,
      solicitadas: cantidad(fila.solicitadas),
      regulares: cantidad(fila.regulares),
      excepciones: cantidad(fila.excepciones),
    }
  })

  const totalPedido = {
    solicitadas: cantidad(totales.solicitadas),
    regulares: cantidad(totales.regulares),
    excepciones: cantidad(totales.excepciones),
  }

  let modoAutorizacion = AUTORIZACION_DETALLE
  if (estado === 'Confirmado') modoAutorizacion = AUTORIZACION_PENDIENTE
  else if (estado === 'Rechazado') modoAutorizacion = AUTORIZACION_NINGUNA

  let autorizadoPorComida = []
  let totalAutorizado = null
  if (modoAutorizacion === AUTORIZACION_DETALLE) {
    autorizadoPorComida = COMIDAS_PEDIDO.map((comida) => {
      const fila = filaDeComida(filasComida, comida)
      return {
        comida,
        autorizadas: cantidad(fila.autorizadas),
        no_autorizadas: cantidad(fila.no_autorizadas),
      }
    })
    totalAutorizado = {
      autorizadas: cantidad(totales.autorizadas),
      no_autorizadas: autorizadoPorComida.reduce(
        (suma, fila) => suma + fila.no_autorizadas,
        0,
      ),
    }
  }

  const porMenu = filasMenu
    .map((fila) => ({
      tipo_menu: String(fila?.tipo_menu ?? ''),
      solicitadas: cantidad(fila?.solicitadas),
    }))
    .filter((fila) => fila.tipo_menu && fila.solicitadas > 0)

  return {
    estado,
    pedidoPorComida,
    totalPedido,
    modoAutorizacion,
    autorizadoPorComida,
    totalAutorizado,
    porMenu,
  }
}
