/** Estado en memoria del detalle de un pedido del sector. */
import { ref } from 'vue'
import { defineStore } from 'pinia'
import { obtenerPedido } from '@/services/requests'

/** Consulta un pedido y conserva su resultado mientras la vista lo muestra. */
export const useRequestDetailStore = defineStore('requestDetail', () => {
  const id = ref(null)
  const pedido = ref(null)
  const cargando = ref(false)
  const error = ref(null)

  let secuenciaConsulta = 0
  let controladorConsulta = null
  let claveCargada = null
  let promesaConsultaActiva = null

  /** Cancela la consulta pendiente y descarta cualquier respuesta que llegue tarde. */
  function cancelar() {
    secuenciaConsulta += 1
    controladorConsulta?.abort()
    controladorConsulta = null
    promesaConsultaActiva = null
    cargando.value = false
  }

  /** Cancela la consulta y borra el pedido visible, por ejemplo ante un id inválido. */
  function limpiar() {
    cancelar()
    id.value = null
    pedido.value = null
    error.value = null
    claveCargada = null
  }

  /** Carga el detalle del id indicado sin mostrar datos de otro pedido.
   *
   * @param {number|string} nuevoId Identificador del pedido a consultar.
   * @param {{forzar?: boolean}} [opciones] Permite repetir una consulta ya cargada o fallida.
   * @returns {Promise<void>} Se resuelve al completar o descartar la consulta.
   */
  function cargar(nuevoId, { forzar = false } = {}) {
    const idNormalizado = Number(nuevoId)
    if (!Number.isSafeInteger(idNormalizado) || idNormalizado <= 0) {
      limpiar()
      return Promise.resolve()
    }

    if (id.value !== idNormalizado) {
      // Al cambiar de pedido se borra el anterior antes de iniciar la nueva consulta.
      cancelar()
      id.value = idNormalizado
      pedido.value = null
      error.value = null
      claveCargada = null
    }

    if (!forzar && claveCargada === idNormalizado) return Promise.resolve()
    if (!forzar && promesaConsultaActiva) return promesaConsultaActiva

    cancelar()
    const idConsulta = secuenciaConsulta
    const controlador = new AbortController()
    controladorConsulta = controlador
    cargando.value = true
    error.value = null

    const tarea = (async () => {
      try {
        const respuesta = await obtenerPedido(idNormalizado, controlador.signal)
        if (idConsulta !== secuenciaConsulta) return
        pedido.value = respuesta
        claveCargada = idNormalizado
      } catch (errorConsulta) {
        if (
          idConsulta !== secuenciaConsulta ||
          controlador.signal.aborted ||
          errorConsulta?.name === 'AbortError'
        ) {
          return
        }
        error.value = errorConsulta
        claveCargada = null
      } finally {
        if (idConsulta === secuenciaConsulta) {
          cargando.value = false
          controladorConsulta = null
          promesaConsultaActiva = null
        }
      }
    })()
    promesaConsultaActiva = tarea
    return tarea
  }

  /** Repite la consulta del pedido actual sin cambiar de id.
   *
   * @returns {Promise<void>} Se resuelve al completar el reintento.
   */
  function reintentar() {
    return cargar(id.value, { forzar: true })
  }

  return {
    id,
    pedido,
    cargando,
    error,
    cargar,
    reintentar,
    cancelar,
    limpiar,
  }
})
