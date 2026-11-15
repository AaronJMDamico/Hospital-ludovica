/** Consultas y generación de almuerzos autorizados para residentes. */
import { http } from './httpClient'

/** Obtiene todas las páginas del personal activo de tipo Residente.
 *
 * @returns {Promise<object[]>} Residentes activos disponibles para la operación.
 */
export async function listarResidentesActivos() {
  const personas = []
  let pagina = 1
  let paginas = 1

  do {
    const respuesta = await http.get('personnel', {
      tipo_personal: 'Residente',
      estado: 'activo',
      page: pagina,
    })
    personas.push(...(respuesta.items ?? []))
    paginas = Number(respuesta.paginas ?? pagina)
    pagina += 1
  } while (pagina <= paginas)

  return personas
}

/** Genera almuerzos autorizados para una fecha o rango y exclusiones puntuales.
 *
 * @param {{fecha_inicio: string, fecha_fin?: string, excluir_person_ids: number[]}} datos Datos validados del formulario.
 * @returns {Promise<object>} Cantidad generada, fechas y personas omitidas.
 */
export function generarAlmuerzosResidentes(datos) {
  return http.post('resident-lunches', datos)
}
