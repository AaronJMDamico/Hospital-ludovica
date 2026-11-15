/** Consultas y exportaciones de resúmenes operativos. */
import { http } from './httpClient'

/** Consulta totales de pedidos y autorizaciones con los filtros indicados. */
export function obtenerResumenAutorizaciones(filtros) {
  return http.get('summaries/authorizations', filtros)
}

/** Descarga el CSV nominal de comidas autorizadas usando los filtros activos. */
export function descargarComidasAutorizadas(filtros) {
  return http.getBlob('authorized-meals', { ...filtros, formato: 'csv' })
}

/** Descarga el CSV de totales de autorizaciones usando los mismos filtros. */
export function descargarResumenAutorizaciones(filtros) {
  return http.getBlob('summaries/authorizations', { ...filtros, formato: 'csv' })
}
