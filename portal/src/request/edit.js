/** Utilidades puras para preparar y comparar la edición de pedidos. */

/** Extrae las solicitudes y personas originales respetando el orden de incorporación.
 *
 * @param {object|null} pedido Detalle completo recibido por la API.
 * @returns {{solicitudes: {personaId: number, comida: string, ordenOriginal: number}[], personas: object[]}} Borrador inicial de edición.
 */
export function borradorDesdePedido(pedido) {
  const items = Array.isArray(pedido?.items) ? pedido.items : []
  const solicitudes = []
  const personasPorId = new Map()

  items.forEach((item, indice) => {
    const persona = item?.persona
    const comida = typeof item?.tipo_comida === 'string'
      ? item.tipo_comida
      : item?.tipo_comida?.nombre
    if (!persona || !Number.isInteger(persona.id) || !comida) return

    solicitudes.push({ personaId: persona.id, comida, ordenOriginal: indice + 1 })
    if (!personasPorId.has(persona.id)) {
      personasPorId.set(persona.id, {
        id: persona.id,
        dni: persona.dni,
        nombre: persona.nombre,
        apellido: persona.apellido,
        activo: persona.activo,
        menuGuardado: item.tipo_menu ?? persona.tipo_menu ?? null,
      })
    }
  })

  return { solicitudes, personas: [...personasPorId.values()] }
}

/** Construye el body que reemplaza la lista completa de solicitudes del pedido.
 *
 * @param {{personaId: number, comida: string}[]} solicitudesOrdenadas Solicitudes en orden de incorporación.
 * @returns {{items: {persona_id: number, tipo_comida: string}[]}} Body para PUT /api/requests/{id}.
 */
export function cuerpoActualizacion(solicitudesOrdenadas) {
  return {
    items: (Array.isArray(solicitudesOrdenadas) ? solicitudesOrdenadas : []).map(
      ({ personaId, comida }) => ({ persona_id: personaId, tipo_comida: comida }),
    ),
  }
}

/** Compara las combinaciones de persona y comida entre el original y el borrador.
 *
 * @param {{personaId: number, comida: string}[]} originales Solicitudes existentes al cargar el pedido.
 * @param {{personaId: number, comida: string}[]} actuales Solicitudes del borrador actual.
 * @returns {{agregadas: object[], quitadas: object[], sinCambios: boolean}} Diferencias como listas de solicitudes.
 */
export function resumenCambios(originales, actuales) {
  const clave = (solicitud) => `${solicitud.personaId}:${solicitud.comida}`
  const mapaOriginal = new Map((Array.isArray(originales) ? originales : []).map((fila) => [clave(fila), fila]))
  const mapaActual = new Map((Array.isArray(actuales) ? actuales : []).map((fila) => [clave(fila), fila]))
  const agregadas = [...mapaActual.entries()]
    .filter(([identificador]) => !mapaOriginal.has(identificador))
    .map(([, fila]) => fila)
  const quitadas = [...mapaOriginal.entries()]
    .filter(([identificador]) => !mapaActual.has(identificador))
    .map(([, fila]) => fila)

  return { agregadas, quitadas, sinCambios: agregadas.length === 0 && quitadas.length === 0 }
}
