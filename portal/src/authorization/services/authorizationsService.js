import { http } from '@/services/httpClient'

/**
 * Acceso a la API del módulo de autorización. Solo contiene llamadas:
 * ninguna regla de negocio ni estado de pantalla. El cliente HTTP ya agrega el
 * token, toma la URL base del entorno y descarta los parámetros vacíos.
 */

/** Lista pedidos con filtros (GET /api/authorizations). */
export const listarPedidos = (params) => http.get('authorizations', params)

/** Fechas con pedidos para marcar el calendario (GET /api/authorization-dates). */
export const listarFechasConPedidos = (params) => http.get('authorization-dates', params)

// --- Detalle, autorización y rechazo de un pedido ---------------------------
// Siguen la regla del archivo: solo llamadas, sin reglas de negocio.

/** Detalle nominado de un pedido, con su `fecha_modificacion` (GET /api/authorizations/{id}). */
export const obtenerPedido = (id) => http.get(`authorizations/${id}`)

/**
 * Autoriza o corrige un pedido (PUT /api/authorizations/{id}).
 * `fecha_modificacion` es la versión que el usuario vio: si el pedido cambió
 * mientras lo revisaba, la API responde 409. La clave viaja SIEMPRE, incluso
 * con valor null, porque el controlador la exige.
 */
export const resolverPedido = (id, fechaModificacion, solicitudes) =>
  http.put(`authorizations/${id}`, { fecha_modificacion: fechaModificacion, solicitudes })

/** Rechaza el pedido completo; el motivo es obligatorio (POST /api/authorizations/{id}/reject). */
export const rechazarPedido = (id, motivo) => http.post(`authorizations/${id}/reject`, { motivo })

/** Catálogos para poblar los filtros. */
export const listarSectores = () => http.get('sectors')
export const listarTiposComida = () => http.get('food-types')
export const listarTiposMenu = () => http.get('menu-types')
