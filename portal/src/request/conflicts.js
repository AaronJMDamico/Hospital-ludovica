/** Verifica que un valor sea una fecha de calendario AAAA-MM-DD.
 *
 * @param {unknown} valor Valor que se quiere validar.
 * @returns {boolean} True si representa una fecha válida.
 */
function esFechaIsoValida(valor) {
  if (typeof valor !== 'string') return false
  const partes = /^(\d{4})-(\d{2})-(\d{2})$/.exec(valor)
  if (!partes) return false
  const [, anio, mes, dia] = partes.map(Number)
  const fecha = new Date(Date.UTC(anio, mes - 1, dia))
  return (
    fecha.getUTCFullYear() === anio && fecha.getUTCMonth() === mes - 1 && fecha.getUTCDate() === dia
  )
}

/** Interpreta los formatos reconocidos del error 409 de creación de pedidos.
 *
 * @param {{status?: number, message?: string, detalles?: object}|null} error Error normalizado por el cliente HTTP.
 * @returns {{tipo: string, mensaje: string, fechas?: object[], residentes?: object[]}|null} Conflicto normalizado o null si no es 409.
 */
export function interpretarConflictoPedido(error) {
  if (error?.status !== 409) return null

  const mensaje = typeof error.message === 'string' ? error.message : ''
  const detalles = error.detalles

  if (Array.isArray(detalles?.fechas)) {
    const fechasPorDia = new Map()
    detalles.fechas.forEach((fila) => {
      if (
        fila &&
        esFechaIsoValida(fila.fecha) &&
        Number.isInteger(fila.request_id) &&
        fila.request_id > 0 &&
        !fechasPorDia.has(fila.fecha)
      ) {
        fechasPorDia.set(fila.fecha, { fecha: fila.fecha, request_id: fila.request_id })
      }
    })
    const fechas = [...fechasPorDia.values()].sort((a, b) => a.fecha.localeCompare(b.fecha))
    if (fechas.length) return { tipo: 'fechas', mensaje, fechas }
  }

  if (Array.isArray(detalles?.residentes)) {
    const residentes = detalles.residentes.flatMap((fila) => {
      const persona = fila?.persona
      const sector = fila?.sector
      if (
        !esFechaIsoValida(fila?.fecha) ||
        !Number.isInteger(persona?.id) ||
        typeof persona?.nombre !== 'string' ||
        typeof persona?.apellido !== 'string' ||
        typeof fila?.tipo_comida !== 'string' ||
        typeof sector?.nombre !== 'string'
      ) {
        return []
      }
      return [
        {
          fecha: fila.fecha,
          persona: {
            id: persona.id,
            nombre: persona.nombre,
            apellido: persona.apellido,
          },
          tipo_comida: fila.tipo_comida,
          sector: {
            id: sector.id,
            nombre: sector.nombre,
          },
        },
      ]
    })
    if (residentes.length) return { tipo: 'residentes', mensaje, residentes }
  }

  return { tipo: 'generico', mensaje }
}
