/** Definición canónica de la ruta de edición de un pedido. */
export const RUTA_EDICION_PEDIDO = Object.freeze({
  nombre: 'request-edit',
  path: 'pedidos/:id/editar',
})

/** Construye el destino nombrado para editar un pedido existente.
 *
 * @param {number|string} id Identificador del pedido.
 * @returns {{name: string, params: {id: string}}} Destino aceptado por RouterLink y Vue Router.
 */
export function rutaEdicionPedido(id) {
  return { name: RUTA_EDICION_PEDIDO.nombre, params: { id: String(id) } }
}
