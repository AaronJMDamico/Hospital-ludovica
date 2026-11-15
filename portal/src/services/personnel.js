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

/**
 * Busca una página de personal según los filtros permitidos por la API.
 *
 * @param {{tipo_personal?: number|string, dni?: string, q?: string, page?: number}} filtros Filtros de tipo, identidad y paginación.
 * @returns {Promise<{items: object[], total: number, pagina: number, paginas: number, por_pagina: number}>} Página recibida de la API.
 */
export function buscarPersonal(filtros = {}) {
  return http.get('personnel', filtros)
}

/**
 * Obtiene los tipos de personal disponibles en el catálogo.
 *
 * @returns {Promise<object[]>} Tipos de personal recibidos de la API.
 */
export async function listarTiposPersonal() {
  const respuesta = await http.get('personnel-types')
  return respuesta.items ?? []
}

/** Obtiene los tipos de menú disponibles en el catálogo.
 *
 * @returns {Promise<object[]>} Tipos de menú recibidos de la API.
 */
export async function listarTiposMenu() {
  const respuesta = await http.get('menu-types')
  return respuesta.items ?? []
}

/**
 * Obtiene los catálogos necesarios para el formulario de personal.
 *
 * @returns {Promise<{tiposMenu: object[], tiposPersonal: object[]}>} Opciones disponibles.
 */
export async function obtenerCatalogosPersonal() {
  const [menus, tipos] = await Promise.all([http.get('menu-types'), http.get('personnel-types')])
  return { tiposMenu: menus.items ?? [], tiposPersonal: tipos.items ?? [] }
}

/**
 * Crea una ficha de Personal Fijo.
 *
 * @param {object} datos Datos validados del formulario.
 * @returns {Promise<object>} Ficha creada.
 */
export function crearPersonal(datos) {
  return http.post('personnel', datos)
}

/**
 * Reemplaza los datos de una ficha de Personal Fijo.
 *
 * @param {number} personaId Identificador de la ficha.
 * @param {object} datos Datos validados del formulario.
 * @returns {Promise<object>} Ficha actualizada.
 */
export function actualizarPersonal(personaId, datos) {
  return http.put(`personnel/${personaId}`, datos)
}

/**
 * Elimina una ficha sin historial o la desactiva si conserva registros asociados.
 *
 * @param {number} personaId Identificador de la ficha.
 * @returns {Promise<{id: number, eliminado: boolean, activo: boolean|null}>} Resultado de la operación.
 */
export function eliminarPersonal(personaId) {
  return http.delete(`personnel/${personaId}`)
}
