/** Consultas de personal disponibles para las pantallas del portal. */
import { http } from './httpClient'

/**
 * Busca una página del personal activo de un sector.
 *
 * @param {number} sectorId Identificador del sector autenticado.
 * @param {{page?: number, dni?: string, nombre?: string, apellido?: string, q?: string}} filtros Filtros de búsqueda y paginación.
 * @returns {Promise<{items: object[], total: number, pagina: number, paginas: number, por_pagina: number}>} Página recibida de la API.
 */
export function listarPersonalDelSector(sectorId, filtros = {}) {
  return http.get(`sectors/${sectorId}/personnel`, filtros)
}
