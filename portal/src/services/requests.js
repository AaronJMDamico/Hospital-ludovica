/** Operaciones de escritura para pedidos del portal. */
import { http } from './httpClient'

/** Crea los pedidos de todas las fechas no excluidas del período.
 *
 * @param {object} datos Body aceptado por ``POST /api/requests``.
 * @returns {Promise<{items: object[], total: number}>} Pedidos creados.
 */
export function crearPedidos(datos) {
  return http.post('requests', datos)
}
