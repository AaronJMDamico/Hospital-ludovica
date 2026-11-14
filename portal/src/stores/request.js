import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  buscarPersonal,
  listarPersonalDelSector,
  listarTiposPersonal,
} from '@/services/personnel'
import { useAuthStore } from '@/stores/auth'
import { COMIDAS_PEDIDO } from '@/request/constants'
import {
  agregarSolicitud,
  alternarComidaParaTodos,
  alternarTodasLasComidas,
  crearEstadoSeleccion,
  listarSolicitudesOrdenadas,
  quitarSolicitud,
  quitarSolicitudesPersona,
} from '@/request/selection'

/** Estado compartido del borrador de pedidos del Jefe de Servicio. */
export const useRequestStore = defineStore('request', () => {
  const authStore = useAuthStore()
  const sectorId = computed(() => authStore.usuario?.sector?.id ?? null)

  const personalSector = ref([])
  const residentesAgregados = ref([])
  const estadoSeleccion = ref(crearEstadoSeleccion())
  const tipoResidenteId = ref(null)

  const cargandoPersonal = ref(false)
  const errorPersonal = ref(null)
  const personalCargado = ref(false)
  const sectorCargadoId = ref(null)
  const cargandoTiposPersonal = ref(false)
  const errorTiposPersonal = ref(null)

  const textoBusquedaResidentes = ref('')
  const residentesEncontrados = ref([])
  const paginaResidentes = ref(1)
  const paginasResidentes = ref(0)
  const totalResidentes = ref(0)
  const busquedaResidentesRealizada = ref(false)
  const cargandoBusquedaResidentes = ref(false)
  const errorBusquedaResidentes = ref(null)
  const errorValidacionBusqueda = ref('')

  let promesaTiposPersonal = null
  let secuenciaBusqueda = 0

  /** Personas del sector primero y residentes en el orden en que se agregaron. */
  const personasDelBorrador = computed(() => [
    ...personalSector.value,
    ...residentesAgregados.value,
  ])

  /** Lista plana de selecciones con la persona y comida ordenadas por incorporación. */
  const solicitudesOrdenadas = computed(() => {
    const personas = new Map(personasDelBorrador.value.map((persona) => [persona.id, persona]))
    return listarSolicitudesOrdenadas(estadoSeleccion.value)
      .map((solicitud) => ({
        persona: personas.get(solicitud.personaId),
        comida: solicitud.comida,
        orden: solicitud.orden,
      }))
      .filter((solicitud) => solicitud.persona)
  })

  /** Indica si hay alguna consulta de esta pantalla en curso. */
  const haySolicitudEnCurso = computed(
    () => cargandoPersonal.value || cargandoTiposPersonal.value || cargandoBusquedaResidentes.value,
  )

  /** Carga en memoria todas las páginas del personal activo del sector de sesión. */
  async function cargarPersonalDelSector() {
    const idSector = sectorId.value
    if (!Number.isInteger(idSector) || idSector <= 0) {
      errorPersonal.value = new Error('La sesión no tiene un sector asignado.')
      return
    }
    if (personalCargado.value && sectorCargadoId.value === idSector) return
    if (cargandoPersonal.value) return

    cargandoPersonal.value = true
    errorPersonal.value = null
    try {
      const personas = []
      let pagina = 1
      let paginas = 1
      do {
        const respuesta = await listarPersonalDelSector(idSector, { page: pagina })
        personas.push(...(respuesta.items ?? []))
        pagina = Number(respuesta.pagina ?? pagina) + 1
        paginas = Number(respuesta.paginas ?? pagina - 1)
      } while (pagina <= paginas)

      personalSector.value = personas.filter(
        (persona) => persona.activo && persona.tipo_personal?.nombre?.toLowerCase() === 'personal fijo',
      )
      personalCargado.value = true
      sectorCargadoId.value = idSector
    } catch (error) {
      errorPersonal.value = error
    } finally {
      cargandoPersonal.value = false
    }
  }

  /** Consulta una vez el catálogo y guarda el id del tipo Residente. */
  async function cargarTipoResidente() {
    if (tipoResidenteId.value !== null) return tipoResidenteId.value
    if (!promesaTiposPersonal) {
      cargandoTiposPersonal.value = true
      errorTiposPersonal.value = null
      promesaTiposPersonal = listarTiposPersonal()
        .then((tipos) => {
          const residente = tipos.find(
            (tipo) => tipo.nombre?.trim().toLowerCase() === 'residente',
          )
          if (!residente) throw new Error('No se encontró el tipo de personal Residente.')
          tipoResidenteId.value = residente.id
          return residente.id
        })
        .catch((error) => {
          errorTiposPersonal.value = error
          throw error
        })
        .finally(() => {
          cargandoTiposPersonal.value = false
          promesaTiposPersonal = null
        })
    }
    return promesaTiposPersonal
  }

  /** Inicia en paralelo la carga del listado fijo y el catálogo de tipos. */
  async function cargarDatosIniciales() {
    await Promise.allSettled([cargarPersonalDelSector(), cargarTipoResidente()])
  }

  /** Limpia resultados y errores de búsqueda sin alterar el borrador. */
  function limpiarBusquedaResidentes() {
    secuenciaBusqueda += 1
    textoBusquedaResidentes.value = ''
    residentesEncontrados.value = []
    paginaResidentes.value = 1
    paginasResidentes.value = 0
    totalResidentes.value = 0
    busquedaResidentesRealizada.value = false
    cargandoBusquedaResidentes.value = false
    errorBusquedaResidentes.value = null
    errorValidacionBusqueda.value = ''
  }

  /**
   * Busca residentes activos por DNI o coincidencia combinada de nombre y apellido.
   *
   * @param {string} texto DNI o texto de nombre y apellido.
   * @param {number} [pagina=1] Página solicitada.
   */
  async function buscarResidentes(texto, pagina = 1) {
    const consulta = String(texto ?? '').trim()
    textoBusquedaResidentes.value = consulta
    if (!consulta) {
      limpiarBusquedaResidentes()
      return
    }

    const esDni = /^\d+$/.test(consulta)
    if (esDni && consulta.length > 10) {
      secuenciaBusqueda += 1
      residentesEncontrados.value = []
      paginaResidentes.value = 1
      paginasResidentes.value = 0
      totalResidentes.value = 0
      busquedaResidentesRealizada.value = true
      cargandoBusquedaResidentes.value = false
      errorBusquedaResidentes.value = null
      errorValidacionBusqueda.value = 'El DNI debe contener solo números y no superar los 10 dígitos.'
      return
    }

    errorValidacionBusqueda.value = ''
    errorBusquedaResidentes.value = null
    busquedaResidentesRealizada.value = true
    if (tipoResidenteId.value === null) {
      try {
        await cargarTipoResidente()
      } catch (error) {
        errorBusquedaResidentes.value = error
        return
      }
    }

    const idBusqueda = ++secuenciaBusqueda
    cargandoBusquedaResidentes.value = true
    try {
      const filtros = {
        tipo_personal: tipoResidenteId.value,
        page: pagina,
        ...(esDni ? { dni: consulta } : { q: consulta }),
      }
      const respuesta = await buscarPersonal(filtros)
      if (idBusqueda !== secuenciaBusqueda) return
      residentesEncontrados.value = respuesta.items ?? []
      paginaResidentes.value = respuesta.pagina ?? pagina
      paginasResidentes.value = respuesta.paginas ?? 0
      totalResidentes.value = respuesta.total ?? 0
    } catch (error) {
      if (idBusqueda === secuenciaBusqueda) errorBusquedaResidentes.value = error
    } finally {
      if (idBusqueda === secuenciaBusqueda) cargandoBusquedaResidentes.value = false
    }
  }

  /** Agrega al borrador un Residente activo que proviene del resultado de búsqueda. */
  function agregarResidente(persona) {
    if (
      !persona?.activo ||
      persona.tipo_personal?.id !== tipoResidenteId.value ||
      residentesAgregados.value.some((actual) => actual.id === persona.id) ||
      personalSector.value.some((actual) => actual.id === persona.id)
    ) {
      return false
    }
    residentesAgregados.value = [...residentesAgregados.value, persona]
    return true
  }

  /** Quita un Residente agregado y todas las comidas que tenía seleccionadas. */
  function quitarResidente(personaId) {
    if (!residentesAgregados.value.some((persona) => persona.id === personaId)) return
    residentesAgregados.value = residentesAgregados.value.filter(
      (persona) => persona.id !== personaId,
    )
    estadoSeleccion.value = quitarSolicitudesPersona(estadoSeleccion.value, personaId)
  }

  /** Indica si la combinación de una persona y una comida está seleccionada. */
  function tieneSeleccion(personaId, comida) {
    return estadoSeleccion.value.solicitudes.has(`${personaId}:${comida}`)
  }

  /** Alterna una comida individual y agrega las nuevas al final del orden. */
  function alternarComida(personaId, comida) {
    const persona = personasDelBorrador.value.find((actual) => actual.id === personaId)
    if (!persona || !COMIDAS_PEDIDO.includes(comida)) return
    estadoSeleccion.value = tieneSeleccion(personaId, comida)
      ? quitarSolicitud(estadoSeleccion.value, personaId, comida)
      : agregarSolicitud(estadoSeleccion.value, persona, comida)
  }

  /** Alterna una comida para todo el borrador siguiendo el orden visible de personas. */
  function alternarComidaParaTodosDelBorrador(comida) {
    if (!COMIDAS_PEDIDO.includes(comida)) return
    estadoSeleccion.value = alternarComidaParaTodos(
      estadoSeleccion.value,
      personasDelBorrador.value,
      comida,
    )
  }

  /** Alterna las cuatro comidas de una persona en el orden del catálogo. */
  function alternarTodasLasComidasDePersona(personaId) {
    const persona = personasDelBorrador.value.find((actual) => actual.id === personaId)
    if (!persona) return
    estadoSeleccion.value = alternarTodasLasComidas(estadoSeleccion.value, persona)
  }

  /** Limpia las selecciones y conserva el contador para mantenerlo creciente. */
  function limpiarSeleccion() {
    estadoSeleccion.value = crearEstadoSeleccion(estadoSeleccion.value.siguienteOrden)
  }

  return {
    sectorId,
    COMIDAS_PEDIDO,
    personalSector,
    residentesAgregados,
    personasDelBorrador,
    solicitudesOrdenadas,
    tipoResidenteId,
    cargandoPersonal,
    errorPersonal,
    cargandoTiposPersonal,
    errorTiposPersonal,
    textoBusquedaResidentes,
    residentesEncontrados,
    paginaResidentes,
    paginasResidentes,
    totalResidentes,
    busquedaResidentesRealizada,
    cargandoBusquedaResidentes,
    errorBusquedaResidentes,
    errorValidacionBusqueda,
    haySolicitudEnCurso,
    cargarDatosIniciales,
    cargarPersonalDelSector,
    buscarResidentes,
    limpiarBusquedaResidentes,
    agregarResidente,
    quitarResidente,
    tieneSeleccion,
    alternarComida,
    alternarComidaParaTodosDelBorrador,
    alternarTodasLasComidasDePersona,
    limpiarSeleccion,
  }
})
