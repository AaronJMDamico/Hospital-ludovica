/** Definiciones canónicas de las rutas relacionadas con pedidos. */
export const RUTA_EDICION_PEDIDO = Object.freeze({
  nombre: 'request-edit',
  path: 'pedidos/:id/editar',
})

export const RUTA_HISTORIAL_PEDIDOS = Object.freeze({
  nombre: 'request-history',
  path: 'pedidos/historial',
})

export const RUTA_DETALLE_PEDIDO = Object.freeze({
  nombre: 'request-detail',
  path: 'pedidos/:id',
})

/** Construye el destino nombrado para editar un pedido existente.
 *
 * @param {number|string} id Identificador del pedido.
 * @returns {{name: string, params: {id: string}}} Destino aceptado por RouterLink y Vue Router.
 */
export function rutaEdicionPedido(id) {
  return { name: RUTA_EDICION_PEDIDO.nombre, params: { id: String(id) } }
}

/** Construye el destino nombrado para consultar el historial del sector. */
export function rutaHistorialPedidos() {
  return { name: RUTA_HISTORIAL_PEDIDOS.nombre }
}

/** Construye el destino nombrado para consultar un pedido.
 *
 * @param {number|string} id Identificador del pedido.
 * @returns {{name: string, params: {id: string}}} Destino aceptado por RouterLink y Vue Router.
 */
export function rutaDetallePedido(id) {
  return { name: RUTA_DETALLE_PEDIDO.nombre, params: { id: String(id) } }
}
