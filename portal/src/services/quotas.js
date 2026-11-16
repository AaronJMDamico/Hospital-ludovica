/** Operaciones del portal para consultar y administrar cupos. */
import { http } from './httpClient'

/** Lista una página de cupos con filtros opcionales. */
export function listarCupos(filtros = {}) {
  return http.get('quotas', filtros)
}

/** Obtiene los sectores activos disponibles para asignar un cupo. */
export async function listarSectoresActivos() {
  const respuesta = await http.get('sectors')
  return (respuesta.items ?? []).filter((sector) => sector.nombre?.trim().toLowerCase() !== 'residentes')
}

/** Crea un cupo para un sector y tipo de comida. */
export function crearCupo(datos) {
  return http.post('quotas', datos)
}

/** Reemplaza los datos de un cupo existente. */
export function actualizarCupo(id, datos) {
  return http.put(`quotas/${id}`, datos)
}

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
