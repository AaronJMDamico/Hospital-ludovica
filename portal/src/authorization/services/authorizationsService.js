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

/** Catálogos para poblar los filtros. */
export const listarSectores = () => http.get('sectors')
export const listarTiposComida = () => http.get('food-types')
export const listarTiposMenu = () => http.get('menu-types')
