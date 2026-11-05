import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { http } from '@/services/httpClient'

const DURACION_MINIMA_CARGA_MS = 1500

/** Almacena la configuración pública que necesitan las interfaces del portal. */
export const useConfigurationStore = defineStore('configuration', () => {
  const configuracion = ref(null)
  const cargando = ref(false)
  const error = ref(null)
  let solicitudActualizacion = null

  /** Indica si el portal está en mantenimiento según la última configuración recibida. */
  const sitioEnMantenimiento = computed(
    () => configuracion.value?.sitio_en_mantenimiento ?? false,
  )

  /** Mensaje configurado para la pantalla de mantenimiento. */
  const mensajeMantenimiento = computed(
    () => configuracion.value?.mensaje_mantenimiento ?? '',
  )

  /**
   * Consulta y almacena la configuración pública del sistema.
   *
   * @returns {Promise<object>} Configuración recibida desde la API.
   * @throws {import('@/services/httpClient').ApiError} Si falla la solicitud.
   */
  async function cargarConfiguracion() {
    cargando.value = true
    error.value = null

    const [resultadoSolicitud] = await Promise.allSettled([
      http.get('configuration', undefined, { auth: false }),
      new Promise((resolver) => setTimeout(resolver, DURACION_MINIMA_CARGA_MS)),
    ])

    try {
      if (resultadoSolicitud.status === 'rejected') throw resultadoSolicitud.reason
      configuracion.value = resultadoSolicitud.value
      return configuracion.value
    } catch (fallo) {
      error.value = fallo
      throw fallo
    } finally {
      cargando.value = false
    }
  }

  /**
   * Actualiza la configuración para confirmar si un 503 corresponde a mantenimiento.
   *
   * @returns {Promise<object>} Configuración recibida desde la API.
   */
  function actualizarConfiguracion() {
    if (!solicitudActualizacion) {
      solicitudActualizacion = http
        .get('configuration', undefined, { auth: false })
        .then((datos) => {
          configuracion.value = datos
          return datos
        })
        .finally(() => {
          solicitudActualizacion = null
        })
    }

    return solicitudActualizacion
  }

  return {
    configuracion,
    cargando,
    error,
    sitioEnMantenimiento,
    mensajeMantenimiento,
    cargarConfiguracion,
    actualizarConfiguracion,
  }
})
