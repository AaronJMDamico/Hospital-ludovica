import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { http } from '@/services/httpClient'

const DURACION_MINIMA_CARGA_MS = 1500

/** Almacena la configuración pública que necesitan las interfaces del portal. */
export const useConfigurationStore = defineStore('configuration', () => {
  const configuracion = ref(null)
  const cargando = ref(false)
  const error = ref(null)
  const consultasMantenimiento = ref(0)

  /** Indica si el portal está en mantenimiento según la última configuración recibida. */
  const sitioEnMantenimiento = computed(
    () => configuracion.value?.sitio_en_mantenimiento ?? false,
  )

  /** Mensaje configurado para la pantalla de mantenimiento. */
  const mensajeMantenimiento = computed(
    () => configuracion.value?.mensaje_mantenimiento ?? '',
  )

  /** Cantidad predeterminada de registros por página definida por el sistema. */
  const itemsPorPagina = computed(
    () => configuracion.value?.items_por_pagina ?? 25,
  )

  /** Hora límite (HH:MM) del día anterior para cargar, modificar o eliminar pedidos. */
  const horarioCorte = computed(
    () => configuracion.value?.horario_corte ?? '18:00',
  )

  /** Rangos horarios configurados para cada tipo de comida del día. */
  const horariosComida = computed(() => ({
    desayuno: {
      inicio: configuracion.value?.horario_desayuno_inicio ?? '07:00',
      fin: configuracion.value?.horario_desayuno_fin ?? '10:00',
    },
    almuerzo: {
      inicio: configuracion.value?.horario_almuerzo_inicio ?? '12:00',
      fin: configuracion.value?.horario_almuerzo_fin ?? '15:00',
    },
    merienda: {
      inicio: configuracion.value?.horario_merienda_inicio ?? '15:00',
      fin: configuracion.value?.horario_merienda_fin ?? '18:00',
    },
    cena: {
      inicio: configuracion.value?.horario_cena_inicio ?? '19:00',
      fin: configuracion.value?.horario_cena_fin ?? '22:00',
    },
  }))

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
   * Activa el estado de mantenimiento cuando cualquier solicitud recibe un 503.
   *
   * @param {string} mensaje Mensaje de mantenimiento devuelto por la API.
   */
  function activarMantenimiento(mensaje) {
    cargando.value = false
    configuracion.value = {
      ...configuracion.value,
      sitio_en_mantenimiento: true,
      mensaje_mantenimiento:
        mensaje ||
        configuracion.value?.mensaje_mantenimiento ||
        'El sitio se encuentra en mantenimiento. Intente nuevamente más tarde.',
    }
  }

  /**
   * Consulta si terminó el mantenimiento y actualiza la configuración del portal.
   *
   * @returns {Promise<object>} Configuración recibida desde la API.
   * @throws {import('@/services/httpClient').ApiError} Si falla la solicitud.
   */
  async function verificarEstadoMantenimiento() {
    consultasMantenimiento.value += 1
    const datos = await http.get('configuration', undefined, { auth: false })
    configuracion.value = datos
    if (datos?.sitio_en_mantenimiento === false) {
      consultasMantenimiento.value = 0
    }
    return datos
  }

  return {
    configuracion,
    cargando,
    error,
    sitioEnMantenimiento,
    mensajeMantenimiento,
    itemsPorPagina,
    horarioCorte,
    horariosComida,
    consultasMantenimiento,
    cargarConfiguracion,
    activarMantenimiento,
    verificarEstadoMantenimiento,
  }
})
