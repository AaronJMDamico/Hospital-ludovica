/** Utilidades puras para filtros y presentación del historial de pedidos. */

const CAMPOS_FILTRO = ['fecha_inicio', 'fecha_fin', 'tipo_comida', 'tipo_menu', 'estado']

/** Prepara los parámetros no vacíos aceptados por GET /api/requests.
 *
 * @param {object} filtros Filtros de la interfaz.
 * @param {number} pagina Página solicitada.
 * @returns {object} Parámetros de consulta sin sector ni valores vacíos.
 */
export function construirParametrosHistorial(filtros = {}, pagina = 1) {
  const parametros = {}
  CAMPOS_FILTRO.forEach((campo) => {
    const valor = filtros[campo]
    if (valor !== undefined && valor !== null && String(valor).trim() !== '') {
      parametros[campo] = valor
    }
  })
  if (pagina !== undefined && pagina !== null && String(pagina).trim() !== '') {
    parametros.page = pagina
  }
  if (parametros.tipo_menu !== undefined && /^\d+$/.test(String(parametros.tipo_menu))) {
    parametros.tipo_menu = Number(parametros.tipo_menu)
  }
  return parametros
}

/** Devuelve la ventana de páginas con primera y última página visibles.
 *
 * @param {number} pagina Página actual.
 * @param {number} totalPaginas Cantidad total de páginas.
 * @returns {(number|string)[]} Páginas visibles y puntos suspensivos.
 */
export function obtenerVentanaPaginas(pagina, totalPaginas) {
  const total = Math.max(0, Math.floor(Number(totalPaginas) || 0))
  if (!total) return []

  const actual = Math.min(total, Math.max(1, Math.floor(Number(pagina) || 1)))
  const candidatas = new Set([1, total])
  for (let numero = Math.max(1, actual - 2); numero <= Math.min(total, actual + 2); numero += 1) {
    candidatas.add(numero)
  }

  const ordenadas = [...candidatas].sort((a, b) => a - b)
  return ordenadas.reduce((resultado, numero, indice) => {
    if (indice > 0 && numero - ordenadas[indice - 1] > 1) resultado.push('…')
    resultado.push(numero)
    return resultado
  }, [])
}

/** Calcula el rango visible de resultados en la página actual.
 *
 * @param {number} pagina Página actual, comenzando en uno.
 * @param {number} porPagina Cantidad máxima de elementos por página.
 * @param {number} total Cantidad total de resultados.
 * @returns {string} Texto accesible con el rango de resultados.
 */
export function textoRangoHistorial(pagina, porPagina, total) {
  const cantidad = Math.max(0, Number(total) || 0)
  if (!cantidad) return 'Mostrando 0–0 de 0'

  const desde = (Math.max(1, Number(pagina) || 1) - 1) * Math.max(1, Number(porPagina) || 1) + 1
  const hasta = Math.min(desde + Math.max(1, Number(porPagina) || 1) - 1, cantidad)
  return `Mostrando ${desde}–${hasta} de ${cantidad}`
}

/** Convierte los detalles 400 del listado en errores por campo y mensajes restantes.
 *
 * @param {object|null} detalles Detalles normalizados del error HTTP.
 * @returns {{campos: object, otros: string[]}} Errores listos para la vista.
 */
export function presentarErroresFiltros(detalles) {
  const campos = Object.fromEntries(CAMPOS_FILTRO.map((campo) => [campo, '']))
  const otros = []
  if (!detalles || typeof detalles !== 'object' || Array.isArray(detalles)) return { campos, otros }

  Object.entries(detalles).forEach(([campo, valor]) => {
    const mensaje = typeof valor === 'string' ? valor : JSON.stringify(valor)
    if (Object.hasOwn(campos, campo)) campos[campo] = mensaje
    else otros.push(`${campo}: ${mensaje}`)
  })
  return { campos, otros: [...new Set(otros)] }
}
