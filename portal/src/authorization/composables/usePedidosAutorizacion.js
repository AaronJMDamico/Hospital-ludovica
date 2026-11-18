import { computed, reactive, ref, watch } from 'vue'
import * as api from '../services/authorizationsService'
import { aIso, desdeIso, diasDeGrilla, domingoDe, lunesDe } from '../utils/fechas'

export const MODOS = Object.freeze({ DIA: 'dia', SEMANA: 'semana' })

// Estado que arranca preseleccionado. Vacío = todos. Si el grupo prefiere que
// la pantalla abra solo con pendientes, alcanza con poner 'confirmado'.
const ESTADO_INICIAL = ''

const filtrosIniciales = () => ({
  sector_id: '',
  tipo_comida_id: '',
  tipo_menu_id: '',
  condicion: '',
  estado: ESTADO_INICIAL,
})

/** ApiError guarda el texto en `message`; ApiErrorNotice lee `mensaje`. */
function normalizarError(error) {
  return {
    ...error,
    status: error?.status ?? 0,
    mensaje: error?.message || 'No se pudo completar la consulta.',
    reintentable: Boolean(error?.reintentable),
  }
}

/** Días transcurridos desde la época: sirve para medir distancias entre fechas. */
const numeroDeDia = (iso) => Math.round(desdeIso(iso).getTime() / 86400000)

/**
 * Controlador de la vista principal del Servicio de Alimentación: mantiene el
 * estado (modo, fecha, filtros, página) y coordina las consultas a la API.
 */
export function usePedidosAutorizacion() {
  const modo = ref(MODOS.DIA)
  // Provisoria hasta recibir "hoy" del servidor: el reloj del equipo no es confiable.
  const hoy = ref(aIso(new Date()))
  const mes = reactive({ anio: new Date().getFullYear(), mes: new Date().getMonth() + 1 })
  const fechasConPedidos = ref({}) // { 'AAAA-MM-DD': { pedidos, pendientes, ... } }
  const seleccionada = ref(null)
  const filtros = reactive(filtrosIniciales())
  const catalogos = reactive({ sectores: [], tiposComida: [], tiposMenu: [] })
  const pedidos = ref([])
  const meta = ref({ pagina: 1, paginas: 1, total: 0 })
  const pagina = ref(1)
  const cargandoCalendario = ref(false)
  const cargandoPedidos = ref(false)
  const error = ref(null)

  // Cada consulta lleva un número: si llega una respuesta vieja (el usuario ya
  // cambió de filtro o de día) se descarta, para no mostrar datos desactualizados.
  let ticketCalendario = 0
  let ticketPedidos = 0

  // --- Derivados ------------------------------------------------------------

  /** Período mostrado: un día o la semana (lunes a domingo) de la fecha elegida. */
  const rango = computed(() => {
    if (!seleccionada.value) return null
    return modo.value === MODOS.SEMANA
      ? { desde: lunesDe(seleccionada.value), hasta: domingoDe(seleccionada.value) }
      : { desde: seleccionada.value, hasta: seleccionada.value }
  })

  /** Todo el período es anterior a hoy: la pantalla entera es de solo lectura. */
  const periodoSoloLectura = computed(() => Boolean(rango.value && rango.value.hasta < hoy.value))

  const fechasOrdenadas = computed(() => Object.keys(fechasConPedidos.value).sort())

  // --- Consultas ------------------------------------------------------------

  async function cargarCatalogos() {
    try {
      const [sectores, tiposComida, tiposMenu] = await Promise.all([
        api.listarSectores(),
        api.listarTiposComida(),
        api.listarTiposMenu(),
      ])
      catalogos.sectores = sectores.items
      catalogos.tiposComida = tiposComida.items
      catalogos.tiposMenu = tiposMenu.items
    } catch (e) {
      error.value = normalizarError(e)
    }
  }

  /** Trae las fechas con pedidos de la grilla visible, respetando los 5 filtros. */
  async function cargarCalendario() {
    const grilla = diasDeGrilla(mes.anio, mes.mes)
    const ticket = ++ticketCalendario
    cargandoCalendario.value = true
    try {
      const respuesta = await api.listarFechasConPedidos({
        ...filtros,
        fecha_desde: grilla[0],
        fecha_hasta: grilla[grilla.length - 1],
      })
      if (ticket !== ticketCalendario) return
      hoy.value = respuesta.hoy
      fechasConPedidos.value = Object.fromEntries(respuesta.items.map((i) => [i.fecha, i]))
      vecinasMes.value = {
        anterior: respuesta.anterior ?? null,
        siguiente: respuesta.siguiente ?? null,
      }
      if (!rango.value) aplicarVecinasDelMes()
    } catch (e) {
      if (ticket === ticketCalendario) error.value = normalizarError(e)
    } finally {
      if (ticket === ticketCalendario) cargandoCalendario.value = false
    }
  }

  async function cargarPedidos() {
    const ticket = ++ticketPedidos
    if (!rango.value) {
      pedidos.value = []
      meta.value = { pagina: 1, paginas: 1, total: 0 }
      cargandoPedidos.value = false
      return
    }
    cargandoPedidos.value = true
    try {
      const respuesta = await api.listarPedidos({
        ...filtros,
        fecha_desde: rango.value.desde,
        fecha_hasta: rango.value.hasta,
        pagina: pagina.value,
      })
      if (ticket !== ticketPedidos) return
      pedidos.value = respuesta.items
      meta.value = { pagina: respuesta.pagina, paginas: respuesta.paginas, total: respuesta.total }
    } catch (e) {
      if (ticket !== ticketPedidos) return
      pedidos.value = []
      error.value = normalizarError(e)
    } finally {
      if (ticket === ticketPedidos) cargandoPedidos.value = false
    }
  }

  /**
   * Garantiza que la fecha elegida tenga pedidos. Si no (por ejemplo, tras
   * cambiar un filtro), toma la más cercana a hoy entre las disponibles.
   */
  function ajustarSeleccion() {
    const fechas = fechasOrdenadas.value
    if (fechas.length === 0) {
      seleccionada.value = null
      return
    }
    if (seleccionada.value && fechasConPedidos.value[seleccionada.value]) return
    const referencia = numeroDeDia(seleccionada.value ?? hoy.value)
    seleccionada.value = fechas.reduce((mejor, f) =>
      Math.abs(numeroDeDia(f) - referencia) < Math.abs(numeroDeDia(mejor) - referencia) ? f : mejor,
    )
  }

  /** Recarga calendario y listado completos (filtros nuevos o reintento). */
  async function recargar() {
    error.value = null
    await cargarCalendario()
    ajustarSeleccion()
    await cargarPeriodo()
  }

  /** Carga inicial: catálogos y calendario en paralelo, y abre en el día más cercano a hoy. */
  async function iniciar() {
    error.value = null
    const catalogosPendientes = cargarCatalogos()
    await cargarCalendario()
    // La fecha del servidor manda: si su mes no es el de la grilla provisoria, se recarga.
    const [anioHoy, mesHoy] = hoy.value.split('-').map(Number)
    if (anioHoy !== mes.anio || mesHoy !== mes.mes) {
      mes.anio = anioHoy
      mes.mes = mesHoy
      await cargarCalendario()
    }
    ajustarSeleccion()
    await cargarPeriodo()
    await catalogosPendientes
  }

  // --- Acciones de la interfaz ---------------------------------------------

  // Un cambio en cualquier filtro vuelve a la página 1 y recarga todo. Se vigila el
  // objeto completo: varios cambios a la vez (limpiar filtros) disparan una sola recarga.
  watch(filtros, () => {
    pagina.value = 1
    recargar()
  })

  function aplicarVecinasDelMes() {
  vecinas.value = { anterior: vecinasMes.value.anterior, siguiente: vecinasMes.value.siguiente }
  }

  function limpiarFiltros() {
    Object.assign(filtros, filtrosIniciales())
  }

  function seleccionarFecha(iso) {
    if (!fechasConPedidos.value[iso]) return // defensa: solo se navega a días con datos
    seleccionada.value = iso
    pagina.value = 1
    cargarPeriodo()
  }

  function cambiarModo(nuevoModo) {
    if (nuevoModo === modo.value) return
    modo.value = nuevoModo
    pagina.value = 1
    cargarPeriodo()
  }

  /** Cambiar de mes solo recarga el calendario: el listado conserva el día elegido. */
  async function cambiarMes(delta) {
    const nuevo = new Date(mes.anio, mes.mes - 1 + delta, 1)
    mes.anio = nuevo.getFullYear()
    mes.mes = nuevo.getMonth() + 1
    await cargarCalendario()
  }

// Vecinas del período elegido (las informa el servidor con los mismos filtros).
const vecinas = ref({ anterior: null, siguiente: null })
  const vecinasMes = ref({ anterior: null, siguiente: null })
let ticketVecinas = 0

const fechaAnterior = computed(() => vecinas.value.anterior)
const fechaSiguiente = computed(() => vecinas.value.siguiente)

async function cargarVecinas() {
  const ticket = ++ticketVecinas        // ANTES del early return (ver abajo)
  if (!rango.value) {
    aplicarVecinasDelMes()
    return
  }
  try {
    const respuesta = await api.listarFechasConPedidos({
      ...filtros,
      fecha_desde: rango.value.desde,
      fecha_hasta: rango.value.hasta,
    })
    if (ticket === ticketVecinas) {
      vecinas.value = { anterior: respuesta.anterior, siguiente: respuesta.siguiente }
    }
  } catch (e) {
    if (ticket === ticketVecinas) {
      vecinas.value = { anterior: null, siguiente: null }
      error.value = normalizarError(e)
    }
  }
}

/** Todo lo que depende del período elegido: listado y fechas vecinas. */
const cargarPeriodo = () => Promise.all([cargarPedidos(), cargarVecinas()])

/** Va a una fecha con datos aunque esté fuera del mes visible: mueve el calendario. */
async function irAFecha(iso) {
  seleccionada.value = iso
  pagina.value = 1
  if (!diasDeGrilla(mes.anio, mes.mes).includes(iso)) {
    const [anio, numeroMes] = iso.split('-').map(Number)
    mes.anio = anio
    mes.mes = numeroMes
    await cargarCalendario()
  }
  await cargarPeriodo()
}

const irAnterior = () => fechaAnterior.value && irAFecha(fechaAnterior.value)
const irSiguiente = () => fechaSiguiente.value && irAFecha(fechaSiguiente.value)

  function irAPagina(numero) {
    pagina.value = numero
    cargarPedidos()
  }

  return {
    modo, hoy, mes, fechasConPedidos, seleccionada, filtros, catalogos, pedidos, meta,
    cargandoCalendario, cargandoPedidos, error, rango, periodoSoloLectura,
    fechaAnterior, fechaSiguiente,
    iniciar, recargar, limpiarFiltros, seleccionarFecha, cambiarModo, cambiarMes,
    irAnterior, irSiguiente, irAPagina,
  }
}
