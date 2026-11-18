/** Consultas y operaciones de escritura para pedidos del portal. */
import { http } from './httpClient'
import { construirParametrosHistorial } from '@/request/history'

/** Lista una página del historial del sector usando únicamente filtros con valor.
 *
 * @param {object} filtros Filtros opcionales aceptados por GET /api/requests.
 * @param {number} pagina Página solicitada.
 * @param {AbortSignal} [signal] Señal para cancelar una consulta obsoleta.
 * @returns {Promise<object>} Página de pedidos y resumen del filtro.
 */
export function listarPedidos(filtros = {}, pagina = 1, signal) {
  const params = construirParametrosHistorial(filtros, pagina)
  return http.get('requests', params, { signal })
}

/** Crea los pedidos de todas las fechas no excluidas del período.
 *
 * @param {object} datos Body aceptado por ``POST /api/requests``.
 * @returns {Promise<{items: object[], total: number}>} Pedidos creados.
 */
export function crearPedidos(datos) {
  return http.post('requests', datos)
}

/** Obtiene el detalle de un pedido del sector autenticado.
 *
 * @param {number|string} id Identificador del pedido.
 * @param {AbortSignal} [signal] Señal para cancelar una consulta obsoleta.
 * @returns {Promise<object>} Pedido con sus ítems, totales y, si corresponde, motivo de rechazo.
 */
export function obtenerPedido(id, signal) {
  return http.get(`requests/${encodeURIComponent(id)}`, undefined, { signal })
}

/** Elimina un pedido del sector y recibe null ante la respuesta 204 vacía.
 *
 * @param {number|string} id Identificador del pedido.
 * @param {AbortSignal} [signal] Señal para cancelar la solicitud.
 * @returns {Promise<null>} Respuesta vacía de la API.
 */
export function eliminarPedido(id, signal) {
  return http.delete(`requests/${encodeURIComponent(id)}`, { signal })
}

/** Reemplaza las solicitudes de un pedido Confirmado.
 *
 * @param {number|string} id Identificador del pedido.
 * @param {{persona_id: number, tipo_comida: string}[]} items Lista completa de solicitudes.
 * @param {AbortSignal} [signal] Señal para cancelar la solicitud.
 * @returns {Promise<object>} Pedido actualizado con su detalle completo.
 */
export function actualizarPedido(id, items, signal) {
  return http.put(`requests/${encodeURIComponent(id)}`, { items }, { signal })
}
