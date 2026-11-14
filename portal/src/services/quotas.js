import { http } from './httpClient'

/** Obtiene todas las páginas de cupos visibles para el usuario autenticado.
 *
 * No envía un sector: la API restringe al Jefe de Servicio a su propio sector.
 *
 * @returns {Promise<object[]>} Lista completa de cupos.
 */
export async function listarTodosLosCupos() {
  const cupos = []
  let pagina = 1
  let paginas
  do {
    const respuesta = await http.get('quotas', { page: pagina })
    cupos.push(...(respuesta.items ?? []))
    pagina = Number(respuesta.pagina ?? pagina) + 1
    paginas = Number(respuesta.paginas ?? pagina - 1)
  } while (pagina <= paginas)
  return cupos
}
