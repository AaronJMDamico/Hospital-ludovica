import { computed, reactive, ref } from 'vue'
import { defineStore } from 'pinia'
import { listarPedidos } from '@/services/requests'
import { useAuthStore } from '@/stores/auth'

const FILTROS_INICIALES = Object.freeze({
  fecha_inicio: '',
  fecha_fin: '',
  tipo_comida: '',
  tipo_menu: '',
  estado: '',
})

/** Estado en memoria y consultas paginadas del historial de pedidos del sector. */
export const useRequestHistoryStore = defineStore('requestHistory', () => {
  const authStore = useAuthStore()
  const filtros = reactive({ ...FILTROS_INICIALES })
  const pagina = ref(1)
  const items = ref([])
  const total = ref(0)
  const paginas = ref(0)
  const porPagina = ref(25)
  const resumen = ref({ pedidos: 0, por_estado: [], por_tipo_comida: [] })
  const cargando = ref(false)
  const error = ref(null)

  let secuenciaConsulta = 0
  let controladorConsulta = null
  let claveConsultaActiva = null
  let promesaConsultaActiva = null
  let claveCargada = null
  let sectorCargadoId = null

  const tieneFiltros = computed(() => Object.values(filtros).some((valor) => valor !== ''))

  /** Cancela y descarta cualquier respuesta asociada a filtros anteriores. */
  function cancelarConsultaActiva() {
    secuenciaConsulta += 1
    controladorConsulta?.abort()
    controladorConsulta = null
    claveConsultaActiva = null
    promesaConsultaActiva = null
    cargando.value = false
  }

  /** Cancela la consulta pendiente al abandonar la vista sin registrar errores. */
  function cancelarConsulta() {
    cancelarConsultaActiva()
  }

  /** Actualiza los filtros y vuelve a la primera página cuando algo cambia.
   *
   * @param {object} nuevos Filtros parciales con las claves de la API.
   * @returns {boolean} Indica si se modificó algún filtro.
   */
  function cambiarFiltros(nuevos) {
    let cambio = false
    Object.entries(nuevos).forEach(([campo, valor]) => {
      if (Object.hasOwn(filtros, campo) && filtros[campo] !== valor) {
        filtros[campo] = valor
        cambio = true
      }
    })
    if (!cambio) return false

    cancelarConsultaActiva()
    pagina.value = 1
    error.value = null
    return true
  }

  /** Carga el estado del filtro y la página actuales, descartando respuestas obsoletas.
   *
   * @param {{forzar?: boolean}} [opciones] Permite reintentar una consulta ya fallida.
   * @returns {Promise<void>} Se resuelve al completar o descartar la consulta.
   */
  function cargar({ forzar = false } = {}) {
    const sector = authStore.usuario?.sector?.id ?? null
    if (sectorCargadoId !== sector) {
      // Al cambiar de sesión no se reutilizan pedidos ni totales del sector anterior.
      cancelarConsultaActiva()
      sectorCargadoId = sector
      items.value = []
      total.value = 0
      paginas.value = 0
      resumen.value = { pedidos: 0, por_estado: [], por_tipo_comida: [] }
      claveCargada = null
    }

    const clave = JSON.stringify({ sector, filtros: { ...filtros }, pagina: pagina.value })
    if (!forzar && clave === claveCargada && !error.value) return Promise.resolve()
    if (!forzar && clave === claveConsultaActiva && promesaConsultaActiva) {
      return promesaConsultaActiva
    }

    cancelarConsultaActiva()
    const idConsulta = secuenciaConsulta
    const controlador = new AbortController()
    controladorConsulta = controlador
    claveConsultaActiva = clave
    cargando.value = true
    error.value = null

    const tarea = (async () => {
      try {
        const respuesta = await listarPedidos(filtros, pagina.value, controlador.signal)
        if (idConsulta !== secuenciaConsulta) return
        items.value = respuesta.items ?? []
        total.value = Number(respuesta.total) || 0
        pagina.value = Number(respuesta.pagina) || pagina.value
        paginas.value = Number(respuesta.paginas) || 0
        porPagina.value = Number(respuesta.por_pagina) || 25
        resumen.value = respuesta.resumen ?? {
          pedidos: total.value,
          por_estado: [],
          por_tipo_comida: [],
        }
        claveCargada = clave
      } catch (errorConsulta) {
        if (idConsulta !== secuenciaConsulta || controlador.signal.aborted) return
        error.value = errorConsulta
        claveCargada = null
      } finally {
        if (idConsulta === secuenciaConsulta) {
          cargando.value = false
          controladorConsulta = null
          claveConsultaActiva = null
          promesaConsultaActiva = null
        }
      }
    })()
    promesaConsultaActiva = tarea
    return tarea
  }

  /** Cambia de página y carga los resultados del servidor.
   *
   * @param {number} nueva Página de destino.
   * @returns {Promise<void>} Se resuelve al completar la carga.
   */
  function cambiarPagina(nueva) {
    const destino = Math.min(Math.max(1, Number(nueva) || 1), Math.max(1, paginas.value))
    if (destino === pagina.value) return Promise.resolve()
    cancelarConsultaActiva()
    pagina.value = destino
    error.value = null
    return cargar()
  }

  /** Limpia todos los filtros y recarga desde la primera página.
   *
   * @returns {Promise<void>} Se resuelve al completar la carga.
   */
  function limpiarFiltros() {
    const cambio = cambiarFiltros(FILTROS_INICIALES)
    return cambio ? cargar() : Promise.resolve()
  }

  /** Invalida la consulta almacenada para refrescar el historial en la próxima visita. */
  function invalidar() {
    claveCargada = null
  }

  /** Reintenta la consulta actual incluso si su clave coincide con una carga previa.
   *
   * @returns {Promise<void>} Se resuelve al completar el reintento.
   */
  function reintentar() {
    return cargar({ forzar: true })
  }

  return {
    filtros,
    pagina,
    items,
    total,
    paginas,
    porPagina,
    resumen,
    cargando,
    error,
    tieneFiltros,
    cargar,
    cancelarConsulta,
    cambiarFiltros,
    cambiarPagina,
    limpiarFiltros,
    reintentar,
    invalidar,
  }
})
