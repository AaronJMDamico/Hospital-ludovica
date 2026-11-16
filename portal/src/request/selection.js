import { COMIDAS_PEDIDO } from './constants.js'

/** Crea el estado en memoria de las selecciones y su contador de incorporación. */
export function crearEstadoSeleccion(siguienteOrden = 1) {
  return { solicitudes: new Map(), siguienteOrden }
}

/**
 * Agrega una combinación persona/comida al final del orden actual.
 *
 * @param {{solicitudes: Map, siguienteOrden: number}} estado Estado de selecciones.
 * @param {object} persona Ficha de la persona incorporada.
 * @param {string} comida Nombre canónico de la comida.
 * @returns {{solicitudes: Map, siguienteOrden: number}} Estado actualizado.
 */
export function agregarSolicitud(estado, persona, comida) {
  const clave = `${persona.id}:${comida}`
  if (estado.solicitudes.has(clave)) return estado

  const solicitudes = new Map(estado.solicitudes)
  solicitudes.set(clave, {
    personaId: persona.id,
    comida,
    orden: estado.siguienteOrden,
  })
  return { solicitudes, siguienteOrden: estado.siguienteOrden + 1 }
}

/**
 * Quita una selección sin alterar las posiciones de las demás solicitudes.
 *
 * @param {{solicitudes: Map, siguienteOrden: number}} estado Estado de selecciones.
 * @param {number} personaId Identificador de la persona.
 * @param {string} comida Nombre canónico de la comida.
 * @returns {{solicitudes: Map, siguienteOrden: number}} Estado actualizado.
 */
export function quitarSolicitud(estado, personaId, comida) {
  const clave = `${personaId}:${comida}`
  if (!estado.solicitudes.has(clave)) return estado
  const solicitudes = new Map(estado.solicitudes)
  solicitudes.delete(clave)
  return { solicitudes, siguienteOrden: estado.siguienteOrden }
}

/**
 * Alterna una comida para una lista ordenada de personas.
 *
 * Si todas ya la tienen seleccionada, las quita; si falta alguna, solo agrega
 * las faltantes respetando el orden de la lista.
 *
 * @param {{solicitudes: Map, siguienteOrden: number}} estado Estado de selecciones.
 * @param {object[]} personas Personas del borrador en el orden que deben agregarse.
 * @param {string} comida Nombre canónico de la comida.
 * @returns {{solicitudes: Map, siguienteOrden: number}} Estado actualizado.
 */
export function alternarComidaParaTodos(estado, personas, comida) {
  if (!personas.length) return estado
  const todosSeleccionados = personas.every((persona) =>
    estado.solicitudes.has(`${persona.id}:${comida}`),
  )
  if (todosSeleccionados) {
    return personas.reduce(
      (actual, persona) => quitarSolicitud(actual, persona.id, comida),
      estado,
    )
  }
  return personas.reduce(
    (actual, persona) => agregarSolicitud(actual, persona, comida),
    estado,
  )
}

/**
 * Alterna todas las comidas de una persona en el orden canónico del catálogo.
 *
 * @param {{solicitudes: Map, siguienteOrden: number}} estado Estado de selecciones.
 * @param {object} persona Ficha de la persona.
 * @returns {{solicitudes: Map, siguienteOrden: number}} Estado actualizado.
 */
export function alternarTodasLasComidas(estado, persona) {
  const todasSeleccionadas = COMIDAS_PEDIDO.every((comida) =>
    estado.solicitudes.has(`${persona.id}:${comida}`),
  )
  if (todasSeleccionadas) {
    return COMIDAS_PEDIDO.reduce(
      (actual, comida) => quitarSolicitud(actual, persona.id, comida),
      estado,
    )
  }
  return COMIDAS_PEDIDO.reduce(
    (actual, comida) => agregarSolicitud(actual, persona, comida),
    estado,
  )
}

/**
 * Quita todas las selecciones de una persona, manteniendo el contador creciente.
 *
 * @param {{solicitudes: Map, siguienteOrden: number}} estado Estado de selecciones.
 * @param {number} personaId Identificador de la persona.
 * @returns {{solicitudes: Map, siguienteOrden: number}} Estado actualizado.
 */
export function quitarSolicitudesPersona(estado, personaId) {
  const solicitudes = new Map(estado.solicitudes)
  for (const [clave, solicitud] of solicitudes) {
    if (solicitud.personaId === personaId) solicitudes.delete(clave)
  }
  return { solicitudes, siguienteOrden: estado.siguienteOrden }
}

/**
 * Devuelve las solicitudes planas en el orden en que fueron incorporadas.
 *
 * @param {{solicitudes: Map}} estado Estado de selecciones.
 * @returns {{personaId: number, comida: string, orden: number}[]} Solicitudes ordenadas.
 */
export function listarSolicitudesOrdenadas(estado) {
  return [...estado.solicitudes.values()].sort((a, b) => a.orden - b.orden)
}
