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
