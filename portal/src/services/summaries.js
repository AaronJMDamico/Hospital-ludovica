/** Consultas y exportaciones de resúmenes operativos. */
import { http } from './httpClient'

/** Obtiene los catálogos necesarios para completar los filtros de reportes. */
export function obtenerCatalogosReportes() {
  return Promise.all([
    http.get('sectors', { estado: 'todos' }),
    http.get('menu-types'),
    http.get('food-types'),
  ])
}

/** Consulta totales de pedidos y autorizaciones con los filtros indicados. */
export function obtenerResumenAutorizaciones(filtros) {
  return http.get('summaries/authorizations', filtros)
}

/** Consulta el resumen de pedidos agregado en el servidor. */
export function obtenerResumenPedidos(filtros) {
  return http.get('summaries/requests', filtros)
}

/** Consulta el resumen de entregas agregado en el servidor. */
export function obtenerResumenEntregas(filtros) {
  return http.get('summaries/deliveries', filtros)
}

/** Descarga el CSV nominal de comidas autorizadas usando los filtros activos. */
export function descargarComidasAutorizadas(filtros) {
  return http.getBlob('authorized-meals', { ...filtros, formato: 'csv' })
}

/** Descarga el CSV de totales de autorizaciones usando los mismos filtros. */
export function descargarResumenAutorizaciones(filtros) {
  return http.getBlob('summaries/authorizations', { ...filtros, formato: 'csv' })
}

/** Descarga el CSV de pedidos usando exactamente los filtros activos. */
export function descargarResumenPedidos(filtros) {
  return http.getBlob('summaries/requests', { ...filtros, formato: 'csv' })
}

/** Descarga el CSV de entregas usando exactamente los filtros activos. */
export function descargarResumenEntregas(filtros) {
  return http.getBlob('summaries/deliveries', { ...filtros, formato: 'csv' })
}
