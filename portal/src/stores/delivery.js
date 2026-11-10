/**
 * Store de Pinia para el estado operativo del Modo Kiosco (Sector Comedor).
 *
 * Centraliza el turno de comida activo (automático por horario o manual),
 * la consulta y agrupamiento de comidas autorizadas del día (por DNI, nombre
 * o sector) y la bandeja de personas seleccionadas para la operación de retiro.
 */

import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'
import {
  agruparComidasPorPersona,
  consultarComidasAutorizadas,
  determinarComidaActual,
  formatearFechaIsoLocal,
  formatearFechaVisual,
  listarSectoresComedor,
  obtenerComidasConHorarios,
} from '@/services/delivery'
import { useConfigurationStore } from '@/stores/configuration'

export const useDeliveryStore = defineStore('delivery', () => {
  const configurationStore = useConfigurationStore()

  // Reloj reactivo y cálculo de comida en curso según horarios configurados
  const ahora = ref(new Date())

  const fechaHoyIso = computed(() => formatearFechaIsoLocal(ahora.value))
  const fechaHoyVisual = computed(() => formatearFechaVisual(ahora.value))
  const horaActualVisual = computed(() => {
    const h = String(ahora.value.getHours()).padStart(2, '0')
    const m = String(ahora.value.getMinutes()).padStart(2, '0')
    return `${h}:${m}`
  })

  const comidasConHorarios = computed(() =>
    obtenerComidasConHorarios(configurationStore.horariosComida),
  )

  const deteccionHorario = computed(() =>
    determinarComidaActual(configurationStore.horariosComida, ahora.value),
  )

  const comidaAutomaticaId = computed(() => deteccionHorario.value.comida.id)
  const enHorarioActivo = computed(() => deteccionHorario.value.enCurso)

  const seleccionComidaManualId = ref(null)
  const comidaSeleccionadaId = computed(
    () => seleccionComidaManualId.value ?? comidaAutomaticaId.value,
  )
  const comidaSeleccionada = computed(
    () =>
      comidasConHorarios.value.find((item) => item.id === comidaSeleccionadaId.value) ??
      comidasConHorarios.value[0],
  )

  // Estado de sectores para búsqueda grupal
  const sectores = ref([])
  const cargandoSectores = ref(false)
  const errorSectores = ref(null)
  const sectorSeleccionadoId = ref(null)
  const soloPendientesSector = ref(true)

  // Estado de resultados de búsqueda de comidas autorizadas
  const cargandoBusqueda = ref(false)
  const errorBusqueda = ref(null)
  const busquedaRealizada = ref(false)
  const ultimaDescripcionBusqueda = ref('')
  const detallesAutorizados = ref([])

  // Bandeja de personas seleccionadas para la operación de retiro
  const seleccionRetiroMapa = ref(new Map())
  const personasSeleccionadas = computed(() => Array.from(seleccionRetiroMapa.value.values()))
  const personasSeleccionadasIds = computed(() =>
    personasSeleccionadas.value.map((ficha) => ficha.persona.id),
  )

  /** Fichas de personas agrupadas a partir de los detalles autorizados devueltos por la API. */
  const personasAgrupadas = computed(() => agruparComidasPorPersona(detallesAutorizados.value))

  /**
   * Actualiza la marca de tiempo actual utilizada para evaluar el turno en curso.
   *
   * @param {Date} [nuevaFecha=new Date()] Fecha y hora actual.
   */
  function actualizarReloj(nuevaFecha = new Date()) {
    ahora.value = nuevaFecha
  }

  /**
   * Cambia manualmente el turno de comida activo en el kiosco.
   *
   * @param {number} id Identificador del tipo de comida (1 a 4).
   */
  function seleccionarComidaManual(id) {
    seleccionComidaManualId.value = id === comidaAutomaticaId.value ? null : id
  }

  /** Restaura la selección automática del turno según el reloj del sistema. */
  function restaurarComidaPorHorario() {
    seleccionComidaManualId.value = null
  }

  /**
   * Devuelve la lista de personas encontradas aplicando el filtro de pendientes
   * cuando la búsqueda activa es por sector.
   *
   * @param {'dni'|'nombre'|'sector'} modoBusqueda Modo de búsqueda activo en la vista.
   * @returns {Array<object>} Lista de fichas de personas a mostrar.
   */
  function obtenerPersonasVisibles(modoBusqueda) {
    if (modoBusqueda === 'sector' && soloPendientesSector.value) {
      const clave = comidaSeleccionada.value?.clave ?? 'almuerzo'
      return personasAgrupadas.value.filter(
        (ficha) => ficha.comidas?.[clave]?.estado === 'pendiente',
      )
    }
    return personasAgrupadas.value
  }

  /** Carga los sectores activos desde ``GET /api/sectors`` para el filtro grupal. */
  async function cargarSectores() {
    cargandoSectores.value = true
    errorSectores.value = null
    try {
      sectores.value = await listarSectoresComedor()
    } catch (error) {
      errorSectores.value = error
    } finally {
      cargandoSectores.value = false
    }
  }

  /** Limpia el error de la última búsqueda sin borrar los resultados previos. */
  function limpiarErrorBusqueda() {
    errorBusqueda.value = null
  }

  /** Limpia los resultados de la búsqueda actual sin alterar la bandeja de retiro. */
  function limpiarResultadosBusqueda() {
    detallesAutorizados.value = []
    busquedaRealizada.value = false
    errorBusqueda.value = null
    ultimaDescripcionBusqueda.value = ''
  }

  /**
   * Consulta las comidas autorizadas del día para un número de DNI exacto.
   *
   * @param {string} dni Número de documento ya validado.
   */
  async function buscarPorDni(dni) {
    cargandoBusqueda.value = true
    errorBusqueda.value = null
    try {
      const respuesta = await consultarComidasAutorizadas({
        fecha: fechaHoyIso.value,
        dni,
      })
      detallesAutorizados.value = respuesta.items
      busquedaRealizada.value = true
      ultimaDescripcionBusqueda.value = `DNI ${dni}`
    } catch (error) {
      errorBusqueda.value = error
    } finally {
      cargandoBusqueda.value = false
    }
  }

  /**
   * Consulta las comidas autorizadas del día por coincidencia parcial de nombre o apellido.
   *
   * @param {string} texto Nombre o apellido buscado.
   */
  async function buscarPorNombre(texto) {
    cargandoBusqueda.value = true
    errorBusqueda.value = null
    try {
      const respuesta = await consultarComidasAutorizadas({
        fecha: fechaHoyIso.value,
        nombre: texto,
      })
      detallesAutorizados.value = respuesta.items
      busquedaRealizada.value = true
      ultimaDescripcionBusqueda.value = `"${texto}"`
    } catch (error) {
      errorBusqueda.value = error
    } finally {
      cargandoBusqueda.value = false
    }
  }

  /**
   * Consulta todas las comidas autorizadas del día para un sector del hospital.
   *
   * @param {number} [sectorId=sectorSeleccionadoId.value] Identificador del sector elegido.
   */
  async function buscarPorSector(sectorId = sectorSeleccionadoId.value) {
    if (!sectorId) return
    sectorSeleccionadoId.value = sectorId
    const sectorObj = sectores.value.find((s) => s.id === sectorId)

    cargandoBusqueda.value = true
    errorBusqueda.value = null
    try {
      const respuesta = await consultarComidasAutorizadas({
        fecha: fechaHoyIso.value,
        sector_id: sectorId,
      })
      detallesAutorizados.value = respuesta.items
      busquedaRealizada.value = true
      ultimaDescripcionBusqueda.value = sectorObj
        ? `Sector ${sectorObj.nombre}`
        : 'Sector seleccionado'
    } catch (error) {
      errorBusqueda.value = error
    } finally {
      cargandoBusqueda.value = false
    }
  }

  /**
   * Incorpora o quita una persona de la bandeja de retiro del turno actual.
   *
   * @param {object} ficha Ficha agrupada de la persona.
   */
  function alternarSeleccionPersona(ficha) {
    const id = ficha?.persona?.id
    if (!id) return
    const copia = new Map(seleccionRetiroMapa.value)
    if (copia.has(id)) {
      copia.delete(id)
    } else {
      copia.set(id, ficha)
    }
    seleccionRetiroMapa.value = copia
  }

  /**
   * Agrega en un toque a todas las personas de la lista provista que tengan pendiente
   * de retirar la comida del turno actual.
   *
   * @param {Array<object>} [listaPersonas=personasAgrupadas.value] Personas visibles en pantalla.
   */
  function seleccionarTodasPendientes(listaPersonas = personasAgrupadas.value) {
    const clave = comidaSeleccionada.value?.clave ?? 'almuerzo'
    const copia = new Map(seleccionRetiroMapa.value)
    for (const ficha of listaPersonas) {
      if (ficha.comidas?.[clave]?.estado === 'pendiente') {
        copia.set(ficha.persona.id, ficha)
      }
    }
    seleccionRetiroMapa.value = copia
  }

  /** Vacía por completo la bandeja de personas seleccionadas para retiro. */
  function limpiarSeleccionRetiro() {
    seleccionRetiroMapa.value = new Map()
  }

  /** Reinicia tanto la búsqueda como la bandeja de retiro (útil al volver al inicio). */
  function reiniciarOperacionKiosco() {
    limpiarResultadosBusqueda()
    limpiarSeleccionRetiro()
    sectorSeleccionadoId.value = null
  }

  // Si cambia el turno de comida, conserva en la bandeja solo quienes tengan pendiente ese turno
  watch(comidaSeleccionadaId, () => {
    const clave = comidaSeleccionada.value?.clave ?? 'almuerzo'
    const copia = new Map()
    for (const [id, ficha] of seleccionRetiroMapa.value.entries()) {
      if (ficha.comidas?.[clave]?.estado === 'pendiente') {
        copia.set(id, ficha)
      }
    }
    seleccionRetiroMapa.value = copia
  })

  return {
    ahora,
    fechaHoyIso,
    fechaHoyVisual,
    horaActualVisual,
    comidasConHorarios,
    comidaAutomaticaId,
    enHorarioActivo,
    comidaSeleccionadaId,
    comidaSeleccionada,
    sectores,
    cargandoSectores,
    errorSectores,
    sectorSeleccionadoId,
    soloPendientesSector,
    cargandoBusqueda,
    errorBusqueda,
    busquedaRealizada,
    ultimaDescripcionBusqueda,
    personasAgrupadas,
    personasSeleccionadas,
    personasSeleccionadasIds,
    actualizarReloj,
    seleccionarComidaManual,
    restaurarComidaPorHorario,
    obtenerPersonasVisibles,
    cargarSectores,
    limpiarResultadosBusqueda,
    buscarPorDni,
    buscarPorNombre,
    buscarPorSector,
    alternarSeleccionPersona,
    seleccionarTodasPendientes,
    limpiarSeleccionRetiro,
    reiniciarOperacionKiosco,
  }
})
