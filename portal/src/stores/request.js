import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  buscarPersonal,
  listarPersonalDelSector,
  listarTiposMenu,
  listarTiposPersonal,
} from '@/services/personnel'
import { actualizarPedido, crearPedidos } from '@/services/requests'
import { listarTodosLosCupos } from '@/services/quotas'
import { normalizarDni, normalizarTexto } from '@/services/validators'
import { useAuthStore } from '@/stores/auth'
import { useConfigurationStore } from '@/stores/configuration'
import { COMIDAS_PEDIDO } from '@/request/constants'
import { interpretarConflictoPedido } from '@/request/conflicts'
import { borradorDesdePedido, cuerpoActualizacion, resumenCambios } from '@/request/edit'
import { calcularEstimacion, prepararResultadoDefinitivo } from '@/request/quota'
import {
  esFinDeSemana,
  fechaDisponible,
  generarFechasPeriodo,
  obtenerLimiteCorte,
  obtenerPrimeraFechaDisponible,
} from '@/request/dates'
import {
  agregarSolicitud,
  crearEstadoSeleccion,
  listarSolicitudesOrdenadas,
  quitarSolicitud,
  quitarSolicitudesPersona,
} from '@/request/selection'

/** Estado compartido del borrador de pedidos del Jefe de Servicio. */
export const useRequestStore = defineStore('request', () => {
  const authStore = useAuthStore()
  const configurationStore = useConfigurationStore()
  const sectorId = computed(() => authStore.usuario?.sector?.id ?? null)

  const personalSector = ref([])
  const residentesAgregados = ref([])
  const estadoSeleccion = ref(crearEstadoSeleccion())
  const tipoResidenteId = ref(null)
  const cuposPorComida = ref(Object.fromEntries(COMIDAS_PEDIDO.map((comida) => [comida, 0])))
  const cargandoCupos = ref(false)
  const errorCupos = ref(null)
  const cuposCargados = ref(false)
  const tiposMenu = ref([])
  const cargandoTiposMenu = ref(false)
  const tiposMenuCargados = ref(false)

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

  const periodicidad = ref('diaria')
  const fechaInicio = ref('')
  const fechasExcluidas = ref([])
  const ahora = ref(Date.now())
  const enviandoPedido = ref(false)
  const errorEnvio = ref(null)
  const conflictoSolicitud = ref(null)
  const ultimaRespuesta = ref(null)

  const pedidoId = ref(null)
  const fechaPedido = ref('')
  const originales = ref(new Map())
  const pedidoActualizado = ref(null)
  const personasEdicion = ref(new Map())
  const modoEdicion = computed(() => pedidoId.value !== null)
  let promesaTiposPersonal = null
  let secuenciaBusqueda = 0

  /** Personas del sector primero y residentes en el orden en que se agregaron. */
  const personasDelBorrador = computed(() => {
    const personas = [...personalSector.value, ...residentesAgregados.value]
    if (!modoEdicion.value) return personas
    return personas.map((persona) => {
      const original = personasEdicion.value.get(persona.id)
      return original ? { ...persona, tipo_menu: original.menuGuardado } : persona
    })
  })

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

  /** Solicitudes activas del borrador expresadas con la clave del modo edición. */
  const solicitudesActualesEdicion = computed(() => solicitudesOrdenadas.value.map(({ persona, comida, orden }) => ({
    personaId: persona.id,
    comida,
    orden,
  })))
  /** Comparación entre las selecciones originales y las actuales del pedido. */
  const resumenDeCambios = computed(() => resumenCambios(
    [...originales.value.entries()].map(([clave, ordenOriginal]) => {
      const separador = clave.indexOf(':')
      return {
        personaId: Number(clave.slice(0, separador)),
        comida: clave.slice(separador + 1),
        ordenOriginal,
      }
    }),
    solicitudesActualesEdicion.value,
  ))
  /** Indica si el borrador de edición contiene al menos una diferencia. */
  const hayCambios = computed(() => modoEdicion.value && !resumenDeCambios.value.sinCambios)
  /** Habilita guardar solo si queda alguna solicitud y hay cambios que persistir. */
  const puedeGuardarEdicion = computed(() => Boolean(
    modoEdicion.value &&
    solicitudesOrdenadas.value.length &&
    hayCambios.value &&
    !enviandoPedido.value,
  ))
  /** Estima condiciones y totales mientras la consulta de cupos está disponible. */
  const estimacionCupos = computed(() => {
    if (!cuposCargados.value || errorCupos.value) return null
    return calcularEstimacion(solicitudesOrdenadas.value, cuposPorComida.value, tiposMenu.value)
  })
  const comidasConExcepciones = computed(
    () => estimacionCupos.value?.porComida.filter((comida) => comida.excepciones > 0) ?? [],
  )
  const estimacionesPorClave = computed(() => estimacionCupos.value?.porClave ?? {})

  /** Prepara el resultado definitivo exclusivamente con la respuesta del servidor. */
  const resultadoDefinitivo = computed(() => prepararResultadoDefinitivo(ultimaRespuesta.value))

  /** Solo habilita fechas cuando la configuración real del servidor ya llegó. */
  const configuracionDisponible = computed(() =>
    Boolean(
      configurationStore.configuracion &&
      !configurationStore.error &&
      /^\d{2}:\d{2}$/.test(configurationStore.configuracion.horario_corte ?? ''),
    ),
  )

  /** Primera fecha cuyo corte todavía no venció, según el reloj local. */
  const primeraFechaDisponible = computed(() => {
    if (!configuracionDisponible.value) return ''
    return obtenerPrimeraFechaDisponible(configurationStore.horarioCorte, new Date(ahora.value))
  })

  /** Mensaje único de validación para la fecha de inicio. */
  const errorFechaInicio = computed(() => {
    if (!configuracionDisponible.value) return ''
    if (!fechaInicio.value) return 'Elegí una fecha de inicio.'
    if (!/^\d{4}-\d{2}-\d{2}$/.test(fechaInicio.value)) {
      return 'Ingresá una fecha válida.'
    }
    if (
      !primeraFechaDisponible.value ||
      fechaInicio.value < primeraFechaDisponible.value ||
      !fechaDisponible(fechaInicio.value, configurationStore.horarioCorte, new Date(ahora.value))
    ) {
      return 'La fecha elegida ya no está disponible. Elegí otra fecha.'
    }
    return ''
  })

  /** Indica si la fecha elegida conserva un corte vigente. */
  const fechaInicioDisponible = computed(
    () => configuracionDisponible.value && !errorFechaInicio.value,
  )

  /** Fechas corridas del período elegido, en orden ascendente. */
  const fechasPeriodo = computed(() => {
    if (!fechaInicioDisponible.value) return []
    return generarFechasPeriodo(fechaInicio.value, periodicidad.value)
  })

  /** Última fecha inclusiva que se enviará al servidor. */
  const fechaFin = computed(() => fechasPeriodo.value.at(-1) ?? '')

  /** Fechas del período que no se excluyeron y generarán pedidos. */
  const fechasParaCrear = computed(() =>
    fechasPeriodo.value.filter((fecha) => !fechasExcluidas.value.includes(fecha)),
  )

  /** Fechas excluidas ordenadas según el período para el body del POST. */
  const fechasExcluidasDelPeriodo = computed(() =>
    fechasPeriodo.value.filter((fecha) => fechasExcluidas.value.includes(fecha)),
  )

  /** Desglose informativo por fecha, derivado de las solicitudes seleccionadas. */
  const vistaPreviaPorDia = computed(() =>
    fechasParaCrear.value.map((fecha) => ({
      fecha,
      cantidad: solicitudesOrdenadas.value.length,
      porComida: COMIDAS_PEDIDO.map((comida) => ({
        comida,
        cantidad: solicitudesOrdenadas.value.filter((solicitud) => solicitud.comida === comida)
          .length,
      })),
      solicitudes: solicitudesOrdenadas.value,
    })),
  )

  /** Límite inclusivo concreto mostrado para la fecha inicial elegida. */
  const limiteFechaInicio = computed(() =>
    fechaInicio.value && configuracionDisponible.value
      ? obtenerLimiteCorte(fechaInicio.value, configurationStore.horarioCorte)
      : null,
  )

  /** Motivo principal para no poder confirmar, sin duplicar el error de fecha. */
  const motivoBloqueoConfirmacion = computed(() => {
    if (!configuracionDisponible.value || errorFechaInicio.value) return ''
    if (!fechasParaCrear.value.length) return 'Incluí al menos un día del período.'
    if (!solicitudesOrdenadas.value.length) {
      return 'Seleccioná al menos una comida para confirmar.'
    }
    return ''
  })

  /** Condiciones mínimas para enviar la carga al servidor. */
  const puedeConfirmar = computed(() =>
    Boolean(
      configuracionDisponible.value &&
      fechaInicioDisponible.value &&
      fechasParaCrear.value.length &&
      solicitudesOrdenadas.value.length &&
      !enviandoPedido.value,
    ),
  )

  /** Indica si hay alguna consulta de esta pantalla en curso. */
  const haySolicitudEnCurso = computed(
    () =>
      cargandoPersonal.value ||
      cargandoTiposPersonal.value ||
      cargandoBusquedaResidentes.value ||
      enviandoPedido.value,
  )

  /** Borra errores del envío cuando el usuario modifica el borrador. */
  function limpiarErrorEnvio() {
    errorEnvio.value = null
  }

  /** Define la primera fecha admisible al iniciar o reiniciar el período. */
  function inicializarFechaInicio() {
    if (!fechaInicio.value && primeraFechaDisponible.value) {
      fechaInicio.value = primeraFechaDisponible.value
    }
  }

  /** Actualiza la referencia al reloj para recalcular el horario de corte. */
  function actualizarAhora() {
    ahora.value = Date.now()
    inicializarFechaInicio()
  }

  /** Cambia periodicidad y descarta exclusiones del período anterior.
   *
   * @param {'diaria'|'semanal'|'mensual'} valor Periodicidad elegida.
   */
  function cambiarPeriodicidad(valor) {
    if (!['diaria', 'semanal', 'mensual'].includes(valor)) return
    periodicidad.value = valor
    fechasExcluidas.value = []
    limpiarErrorEnvio()
    inicializarFechaInicio()
  }

  /** Cambia la fecha inicial y reinicia las exclusiones.
   *
   * @param {string} valor Fecha elegida por el usuario en formato AAAA-MM-DD.
   */
  function cambiarFechaInicio(valor) {
    fechaInicio.value = valor
    fechasExcluidas.value = []
    limpiarErrorEnvio()
  }

  /** Alterna la exclusión de un día que pertenece al período actual.
   *
   * @param {string} fecha Fecha en formato AAAA-MM-DD.
   */
  function alternarExclusion(fecha) {
    if (periodicidad.value === 'diaria' || !fechasPeriodo.value.includes(fecha)) return
    fechasExcluidas.value = fechasExcluidas.value.includes(fecha)
      ? fechasExcluidas.value.filter((actual) => actual !== fecha)
      : [...fechasExcluidas.value, fecha]
    limpiarErrorEnvio()
  }

  /** Excluye sábado y domingo del período semanal o mensual actual. */
  function excluirFinesDeSemana() {
    if (periodicidad.value === 'diaria') return
    fechasExcluidas.value = fechasPeriodo.value.filter(esFinDeSemana)
    limpiarErrorEnvio()
  }

  /** Incluye nuevamente todos los días del período actual. */
  function incluirTodosLosDias() {
    fechasExcluidas.value = []
    limpiarErrorEnvio()
  }

  /** Borra únicamente las referencias que identifican el modo de edición. */
  function limpiarModoEdicion() {
    pedidoId.value = null
    fechaPedido.value = ''
    originales.value = new Map()
    personasEdicion.value = new Map()
  }

  /** Inicializa el borrador de edición respetando datos y órdenes del detalle.
   *
   * @param {object} pedido Pedido completo devuelto por el detalle de la API.
   * @returns {boolean} Indica si el pedido pudo cargarse en el borrador.
   */
  function cargarParaEdicion(pedido) {
    reiniciarBorrador()
    const idNormalizado = Number(pedido?.id)
    if (!Number.isSafeInteger(idNormalizado) || idNormalizado <= 0) return false

    const inicial = borradorDesdePedido(pedido)
    pedidoId.value = idNormalizado
    fechaPedido.value = pedido?.fecha_pedido ?? ''
    originales.value = new Map()
    personasEdicion.value = new Map(inicial.personas.map((persona) => [persona.id, persona]))
    originales.value = new Map()
    estadoSeleccion.value = crearEstadoSeleccion(Math.max(0, ...inicial.solicitudes.map(({ ordenOriginal }) => ordenOriginal)) + 1)
    inicial.solicitudes.forEach(({ personaId, comida, ordenOriginal }) => {
      const clave = `${personaId}:${comida}`
      originales.value.set(clave, ordenOriginal)
      estadoSeleccion.value.solicitudes.set(clave, { personaId, comida, orden: ordenOriginal })
    })

    const personalIds = new Set(personalSector.value.map((persona) => persona.id))
    residentesAgregados.value = inicial.personas
      .filter((persona) => !personalIds.has(persona.id))
      .map((persona) => ({ ...persona, tipo_menu: persona.menuGuardado }))
    errorEnvio.value = null
    conflictoSolicitud.value = null
    ultimaRespuesta.value = null
    pedidoActualizado.value = null
    limpiarBusquedaResidentes()
    return true
  }

  /** Sale del modo edición y reinicia todo el borrador asociado. */
  function salirDeEdicion() {
    pedidoActualizado.value = null
    conflictoSolicitud.value = null
    ultimaRespuesta.value = null
    reiniciarBorrador()
  }
  /** Reinicia selecciones, Residentes y período sin descartar el personal cargado. */
  function reiniciarBorrador() {
    limpiarModoEdicion()
    pedidoActualizado.value = null
    residentesAgregados.value = []
    estadoSeleccion.value = crearEstadoSeleccion()
    periodicidad.value = 'diaria'
    fechasExcluidas.value = []
    fechaInicio.value = primeraFechaDisponible.value
    errorEnvio.value = null
    limpiarBusquedaResidentes()
  }

  /** Guarda los cambios del pedido y conserva el borrador ante cualquier error.
   *
   * @returns {Promise<object|null>} Pedido actualizado o null si no pudo guardarse.
   */
  async function guardarEdicion() {
    if (!puedeGuardarEdicion.value) return null
    enviandoPedido.value = true
    errorEnvio.value = null
    conflictoSolicitud.value = null
    try {
      const body = cuerpoActualizacion(solicitudesOrdenadas.value.map(({ persona, comida }) => ({
        personaId: persona.id,
        comida,
      })))
      const respuesta = await actualizarPedido(pedidoId.value, body.items)
      salirDeEdicion()
      pedidoActualizado.value = respuesta
      return respuesta
    } catch (error) {
      const conflicto = error?.status === 409 ? interpretarConflictoPedido(error) : null
      if (conflicto?.tipo === 'residentes') {
        conflictoSolicitud.value = conflicto
        errorEnvio.value = null
      } else {
        errorEnvio.value = error
      }
      return null
    } finally {
      enviandoPedido.value = false
    }
  }
  /** Crea todos los pedidos del borrador en una única solicitud.
   *
   * @returns {Promise<object|null>} Respuesta completa del servidor o null si falló.
   */
  async function confirmarPedido() {
    if (!puedeConfirmar.value) return null
    enviandoPedido.value = true
    errorEnvio.value = null
    conflictoSolicitud.value = null
    const body = {
      periodicidad: periodicidad.value,
      fecha_inicio: fechaInicio.value,
      fecha_fin: fechaFin.value,
      fechas_excluidas: fechasExcluidasDelPeriodo.value,
      items: solicitudesOrdenadas.value.map(({ persona, comida }) => ({
        persona_id: persona.id,
        tipo_comida: comida,
      })),
    }
    try {
      const respuesta = await crearPedidos(body)
      ultimaRespuesta.value = respuesta
      reiniciarBorrador()
      return respuesta
    } catch (error) {
      if (error?.status === 409) {
        conflictoSolicitud.value = interpretarConflictoPedido(error)
        errorEnvio.value = null
      } else {
        errorEnvio.value = error
      }
      return null
    } finally {
      enviandoPedido.value = false
    }
  }

  /** Carga todas las páginas de cupos del sector que determina la API.
   *
   * @returns {Promise<void>} Se resuelve al guardar el mapa de cupos.
   */
  async function cargarCupos() {
    if (cargandoCupos.value) return
    cargandoCupos.value = true
    errorCupos.value = null
    try {
      const cupos = await listarTodosLosCupos()
      const mapa = Object.fromEntries(COMIDAS_PEDIDO.map((comida) => [comida, 0]))
      cupos.forEach((cupo) => {
        const comida = typeof cupo.comida === 'string' ? cupo.comida : cupo.comida?.nombre
        if (COMIDAS_PEDIDO.includes(comida)) mapa[comida] = Number(cupo.cantidad) || 0
      })
      cuposPorComida.value = mapa
      cuposCargados.value = true
    } catch (error) {
      errorCupos.value = error
      cuposCargados.value = false
    } finally {
      cargandoCupos.value = false
    }
  }

  /** Consulta y cachea el catálogo de menús; el cálculo deriva los usados si falla.
   *
   * @returns {Promise<object[]>} Tipos de menú disponibles o una lista vacía.
   */
  async function cargarTiposMenu() {
    if (tiposMenuCargados.value) return tiposMenu.value
    if (cargandoTiposMenu.value) return tiposMenu.value
    cargandoTiposMenu.value = true
    try {
      tiposMenu.value = await listarTiposMenu()
      tiposMenuCargados.value = true
    } catch {
      tiposMenu.value = []
    } finally {
      cargandoTiposMenu.value = false
    }
    return tiposMenu.value
  }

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
        (persona) =>
          persona.activo && persona.tipo_personal?.nombre?.toLowerCase() === 'personal fijo',
      )
      personalCargado.value = true
      sectorCargadoId.value = idSector
    } catch (error) {
      errorPersonal.value = error
    } finally {
      cargandoPersonal.value = false
    }
  }

  /** Invalida la copia del personal para volver a consultarla al cargar pedidos. */
  function invalidarPersonalDelSector() {
    personalCargado.value = false
  }

  /** Consulta una vez el catálogo y guarda el id del tipo Residente. */
  async function cargarTipoResidente() {
    if (tipoResidenteId.value !== null) return tipoResidenteId.value
    if (!promesaTiposPersonal) {
      cargandoTiposPersonal.value = true
      errorTiposPersonal.value = null
      promesaTiposPersonal = listarTiposPersonal()
        .then((tipos) => {
          const residente = tipos.find((tipo) => tipo.nombre?.trim().toLowerCase() === 'residente')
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
    if (modoEdicion.value) salirDeEdicion()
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
    const consultaOriginal = String(texto ?? '')
    const consulta = normalizarTexto(consultaOriginal)
    const dniNormalizado = normalizarDni(consulta)
    textoBusquedaResidentes.value = consulta
    if (!consulta) {
      limpiarBusquedaResidentes()
      return
    }

    const esDni = /^[\d.\s]+$/.test(consultaOriginal) && /^\d+$/.test(dniNormalizado)
    if (esDni && dniNormalizado.length > 10) {
      secuenciaBusqueda += 1
      residentesEncontrados.value = []
      paginaResidentes.value = 1
      paginasResidentes.value = 0
      totalResidentes.value = 0
      busquedaResidentesRealizada.value = true
      cargandoBusquedaResidentes.value = false
      errorBusquedaResidentes.value = null
      errorValidacionBusqueda.value =
        'El DNI debe contener solo números y no superar los 10 dígitos.'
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
        ...(esDni ? { dni: dniNormalizado } : { q: consulta }),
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
    limpiarErrorEnvio()
    return true
  }

  /** Quita un Residente agregado y todas las comidas que tenía seleccionadas. */
  function quitarResidente(personaId) {
    if (!residentesAgregados.value.some((persona) => persona.id === personaId)) return
    residentesAgregados.value = residentesAgregados.value.filter(
      (persona) => persona.id !== personaId,
    )
    estadoSeleccion.value = quitarSolicitudesPersona(estadoSeleccion.value, personaId)
    limpiarErrorEnvio()
  }

  /** Indica si la combinación de una persona y una comida está seleccionada. */
  function tieneSeleccion(personaId, comida) {
    return estadoSeleccion.value.solicitudes.has(`${personaId}:${comida}`)
  }

  /** Agrega una selección respetando el orden original cuando se edita un pedido.
   *
   * @param {{solicitudes: Map, siguienteOrden: number}} estado Estado de selección actual.
   * @param {object} persona Persona asociada a la selección.
   * @param {string} comida Tipo de comida.
   * @returns {{solicitudes: Map, siguienteOrden: number}} Estado actualizado.
   */
  function agregarSeleccion(estado, persona, comida) {
    const clave = `${persona.id}:${comida}`
    if (estado.solicitudes.has(clave)) return estado
    const ordenOriginal = modoEdicion.value ? originales.value.get(clave) : undefined
    if (ordenOriginal === undefined) return agregarSolicitud(estado, persona, comida)

    const solicitudes = new Map(estado.solicitudes)
    solicitudes.set(clave, { personaId: persona.id, comida, orden: ordenOriginal })
    return { solicitudes, siguienteOrden: estado.siguienteOrden }
  }
  /** Alterna una comida individual y agrega las nuevas al final del orden. */
  function alternarComida(personaId, comida) {
    const persona = personasDelBorrador.value.find((actual) => actual.id === personaId)
    if (!persona || !COMIDAS_PEDIDO.includes(comida)) return
    estadoSeleccion.value = tieneSeleccion(personaId, comida)
      ? quitarSolicitud(estadoSeleccion.value, personaId, comida)
      : agregarSeleccion(estadoSeleccion.value, persona, comida)
    limpiarErrorEnvio()
  }
  /** Alterna una comida para todo el borrador siguiendo el orden visible de personas. */
  function alternarComidaParaTodosDelBorrador(comida) {
    if (!COMIDAS_PEDIDO.includes(comida)) return
    const personas = personasDelBorrador.value
    const todasSeleccionadas = personas.length > 0 && personas.every((persona) =>
      tieneSeleccion(persona.id, comida),
    )
    estadoSeleccion.value = todasSeleccionadas
      ? personas.reduce(
          (actual, persona) => quitarSolicitud(actual, persona.id, comida),
          estadoSeleccion.value,
        )
      : personas.reduce(
          (actual, persona) => agregarSeleccion(actual, persona, comida),
          estadoSeleccion.value,
        )
    limpiarErrorEnvio()
  }
  /** Alterna las cuatro comidas de una persona en el orden del catálogo. */
  function alternarTodasLasComidasDePersona(personaId) {
    const persona = personasDelBorrador.value.find((actual) => actual.id === personaId)
    if (!persona) return
    const todasSeleccionadas = COMIDAS_PEDIDO.every((comida) =>
      tieneSeleccion(personaId, comida),
    )
    estadoSeleccion.value = todasSeleccionadas
      ? COMIDAS_PEDIDO.reduce(
          (actual, comida) => quitarSolicitud(actual, personaId, comida),
          estadoSeleccion.value,
        )
      : COMIDAS_PEDIDO.reduce(
          (actual, comida) => agregarSeleccion(actual, persona, comida),
          estadoSeleccion.value,
        )
    limpiarErrorEnvio()
  }
  /** Limpia las selecciones y conserva el contador para mantenerlo creciente. */
  function limpiarSeleccion() {
    estadoSeleccion.value = crearEstadoSeleccion(estadoSeleccion.value.siguienteOrden)
    limpiarErrorEnvio()
  }

  /** Cierra el panel del último resultado registrado sin alterar el borrador. */
  function cerrarResultado() {
    ultimaRespuesta.value = null
  }

  /** Limpia el panel de conflicto sin modificar el borrador de pedidos.
   *
   * @returns {void} No devuelve ningún valor.
   */
  function limpiarConflictoSolicitud() {
    conflictoSolicitud.value = null
  }

  return {
    modoEdicion,
    pedidoId,
    fechaPedido,
    originales,
    pedidoActualizado,
    resumenDeCambios,
    hayCambios,
    puedeGuardarEdicion,
    cargarParaEdicion,
    salirDeEdicion,
    guardarEdicion,
    sectorId,
    COMIDAS_PEDIDO,
    personalSector,
    residentesAgregados,
    personasDelBorrador,
    solicitudesOrdenadas,
    cuposPorComida,
    cargandoCupos,
    errorCupos,
    cuposCargados,
    tiposMenu,
    cargandoTiposMenu,
    estimacionCupos,
    comidasConExcepciones,
    estimacionesPorClave,
    resultadoDefinitivo,
    periodicidad,
    fechaInicio,
    fechaFin,
    fechasExcluidas,
    fechasPeriodo,
    fechasParaCrear,
    fechasExcluidasDelPeriodo,
    vistaPreviaPorDia,
    configuracionDisponible,
    primeraFechaDisponible,
    fechaInicioDisponible,
    errorFechaInicio,
    limiteFechaInicio,
    motivoBloqueoConfirmacion,
    puedeConfirmar,
    enviandoPedido,
    errorEnvio,
    conflictoSolicitud,
    ultimaRespuesta,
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
    actualizarAhora,
    cambiarPeriodicidad,
    cambiarFechaInicio,
    alternarExclusion,
    excluirFinesDeSemana,
    incluirTodosLosDias,
    confirmarPedido,
    cargarCupos,
    cargarTiposMenu,
    cerrarResultado,
    limpiarConflictoSolicitud,
    reiniciarBorrador,
    cargarDatosIniciales,
    cargarPersonalDelSector,
    invalidarPersonalDelSector,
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
