/** Operaciones del portal para consultar y administrar cupos. */
import { http } from './httpClient'

/** Lista una página de cupos con filtros opcionales. */
export function listarCupos(filtros = {}) {
  return http.get('quotas', filtros)
}

/** Obtiene los sectores activos disponibles para asignar un cupo. */
export async function listarSectoresActivos() {
  const respuesta = await http.get('sectors')
  return respuesta.items ?? []
}

/** Crea un cupo para un sector y tipo de comida. */
export function crearCupo(datos) {
  return http.post('quotas', datos)
}

/** Reemplaza los datos de un cupo existente. */
export function actualizarCupo(id, datos) {
  return http.put(`quotas/${id}`, datos)
}
