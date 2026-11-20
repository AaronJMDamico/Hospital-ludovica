/**
 * MODELO (lógica pura) de la revisión nominada de un pedido.
 *
 * Decisión MVC: aquí no hay Vue, ni HTTP, ni clases CSS. Son funciones puras
 * que reciben datos y devuelven datos, por lo que se pueden probar solas y
 * reutilizar desde cualquier vista o composable.
 */

export const ESTADO = Object.freeze({
  CONFIRMADO: 'Confirmado', // pendiente de autorización
  AUTORIZADO: 'Autorizado',
  RECHAZADO: 'Rechazado',
})

/** Cómo se comporta la pantalla según el pedido abierto. */
export const MODO = Object.freeze({
  REVISION: 'revision', // pendiente: se puede autorizar o rechazar
  CORRECCION: 'correccion', // autorizado vigente: solo se puede corregir
  LECTURA: 'lectura', // día anterior o rechazado: nada es editable
})

export const ACCION = Object.freeze({
  TODAS: 'todas',
  REGULARES: 'regulares',
  NINGUNA: 'ninguna',
})

// La base guarda "Excepcion" sin tilde (ver authorization_validators.py).
const CONDICION_REGULAR = 'Regular'
const CONDICION_EXCEPCION = 'Excepcion'

/**
 * Determina el modo del pedido. La API ya informa `solo_lectura` (calculado en
 * el servidor), así que el cliente no recalcula "día anterior" con su reloj.
 */
export function modoDelPedido(pedido) {
  if (!pedido || pedido.solo_lectura || pedido.tiene_entregas) return MODO.LECTURA
  if (pedido.estado === ESTADO.CONFIRMADO) return MODO.REVISION
  if (pedido.estado === ESTADO.AUTORIZADO) return MODO.CORRECCION
  return MODO.LECTURA // Rechazado: la consigna no permite autorizarlo
}

/**
 * Consigna: el rechazo aplica a pedidos pendientes. Un pedido ya autorizado se
 * deja sin efecto corrigiendo su autorización, no rechazándolo.
 */
export const puedeRechazarPedido = (pedido) => modoDelPedido(pedido) === MODO.REVISION

/** Texto visible de la condición (la API devuelve "Excepcion" sin tilde). */
export function etiquetaCondicion(condicion) {
  if (condicion === CONDICION_REGULAR) return 'Regular'
  if (condicion === CONDICION_EXCEPCION) return 'Excepción'
  return 'Sin condición' // almuerzos de residentes: no tienen condición
}

/**
 * Decisiones de partida: copia local y editable de lo que ya guardó el servidor.
 * Una solicitud pendiente (autorizada = null) arranca como NO autorizada, para
 * que autorizar sea siempre una acción explícita de la persona.
 */
export function decisionesIniciales(pedido) {
  const decisiones = {}
  for (const s of pedido?.solicitudes ?? []) decisiones[s.detalle_id] = s.autorizada === true
  return decisiones
}

/**
 * Acciones rápidas masivas sobre las solicitudes recibidas (las visibles).
 * Devuelve un objeto nuevo para no mutar el estado reactivo desde el modelo.
 */
export function aplicarAccionRapida(solicitudes, decisiones, accion) {
  const nuevas = { ...decisiones }
  for (const s of solicitudes) {
    if (accion === ACCION.TODAS) nuevas[s.detalle_id] = true
    else if (accion === ACCION.REGULARES) nuevas[s.detalle_id] = s.condicion === CONDICION_REGULAR
    else nuevas[s.detalle_id] = false
  }
  return nuevas
}

/** Cantidad de solicitudes cuya decisión difiere de lo guardado en el servidor. */
export function contarCambios(solicitudes, decisiones, originales) {
  return solicitudes.filter((s) => decisiones[s.detalle_id] !== originales[s.detalle_id]).length
}

/**
 * Cuerpo `solicitudes` del PUT. Se envían TODAS las solicitudes del pedido (no
 * solo las visibles por el filtro): así el servidor recibe el estado final
 * completo y ninguna solicitud queda sin decisión por haber estado oculta.
 */
export const armarSolicitudesParaApi = (solicitudes, decisiones) =>
  solicitudes.map((s) => ({ detalle_id: s.detalle_id, autorizada: decisiones[s.detalle_id] === true }))

/**
 * Totales de la VISTA PREVIA: pedidas vs. las que quedarían autorizadas.
 * Se calcula solo sobre el pedido abierto (no descarga períodos completos, lo
 * que la consigna prohíbe). Es informativo: el backend recalcula al guardar y
 * la pantalla pasa a mostrar su respuesta.
 */
export function calcularTotales(solicitudes, decisiones) {
  const total = {
    pedidas: 0, autorizadas: 0,
    regularesPedidas: 0, excepcionesPedidas: 0,
    regularesAutorizadas: 0, excepcionesAutorizadas: 0,
  }
  const grupos = new Map() // clave "comida|menú" -> fila
  for (const s of solicitudes) {
    const autorizada = decisiones[s.detalle_id] === true
    const clave = `${s.tipo_comida}|${s.tipo_menu}`
    if (!grupos.has(clave)) {
      grupos.set(clave, { tipo_comida: s.tipo_comida, tipo_menu: s.tipo_menu, pedidas: 0, autorizadas: 0 })
    }
    const fila = grupos.get(clave)
    fila.pedidas += 1
    total.pedidas += 1
    if (autorizada) { fila.autorizadas += 1; total.autorizadas += 1 }
    if (s.condicion === CONDICION_REGULAR) {
      total.regularesPedidas += 1
      if (autorizada) total.regularesAutorizadas += 1
    } else if (s.condicion === CONDICION_EXCEPCION) {
      total.excepcionesPedidas += 1
      if (autorizada) total.excepcionesAutorizadas += 1
    }
  }
  return { total, porComidaMenu: [...grupos.values()] }
}
