import { computed, ref, toValue } from 'vue'
import * as api from '../services/authorizationsService'
import {
  ACCION, MODO, aplicarAccionRapida, armarSolicitudesParaApi, calcularTotales,
  contarCambios, decisionesIniciales, modoDelPedido, puedeRechazarPedido,
} from '../utils/autorizacion'

/**
 * CONTROLADOR de la pantalla de revisión de un pedido. Mantiene el estado,
 * llama al servicio y aplica el modelo; la vista solo muestra y delega.
 *
 * @param {number|(() => number)} idPedido Id del pedido (o getter reactivo).
 */
export function useAutorizacionPedido(idPedido) {
  const pedido = ref(null)
  const decisiones = ref({}) // { detalle_id: boolean }: copia editable
  const filtroComida = ref('') // solo afecta lo que se ve y las acciones rápidas
  const cargando = ref(false)
  const enviando = ref(false) // evita envíos duplicados (consigna)
  const error = ref(null)
  const exito = ref('')
  // Si el usuario cambia de pedido mientras hay una consulta en vuelo, la
  // respuesta vieja se descarta (mismo criterio que usePedidosAutorizacion).
  let ticket = 0

  // --- Derivados -------------------------------------------------------------
  const modo = computed(() => modoDelPedido(pedido.value))
  const editable = computed(() => modo.value !== MODO.LECTURA)
  const solicitudes = computed(() => pedido.value?.solicitudes ?? [])
  const comidas = computed(() => [...new Set(solicitudes.value.map((s) => s.tipo_comida))])
  const visibles = computed(() =>
    filtroComida.value
      ? solicitudes.value.filter((s) => s.tipo_comida === filtroComida.value)
      : solicitudes.value,
  )
  const originales = computed(() => decisionesIniciales(pedido.value))
  const cambios = computed(() => contarCambios(solicitudes.value, decisiones.value, originales.value))
  const totalesVista = computed(() => calcularTotales(solicitudes.value, decisiones.value))
  // En revisión se puede confirmar aunque no se autorice nada (= no autorizar
  // ninguna). En corrección solo tiene sentido si hay cambios reales.
  const puedeConfirmar = computed(
    () => editable.value && !enviando.value && (modo.value === MODO.REVISION || cambios.value > 0),
  )
  const puedeRechazar = computed(() => puedeRechazarPedido(pedido.value) && !enviando.value)

  // --- Carga -----------------------------------------------------------------
  /** Aplica el pedido recibido y reinicia la copia editable desde el servidor. */
  function aplicarPedido(datos) {
    pedido.value = datos
    decisiones.value = decisionesIniciales(datos)
  }

  async function cargar() {
    const mio = ++ticket
    cargando.value = true
    error.value = null
    try {
      const datos = await api.obtenerPedido(toValue(idPedido))
      if (mio === ticket) aplicarPedido(datos)
    } catch (e) {
      if (mio === ticket) { pedido.value = null; error.value = e }
    } finally {
      if (mio === ticket) cargando.value = false
    }
  }

  // --- Edición local -----------------------------------------------------------
  function alternar(detalleId) {
    if (!editable.value || enviando.value) return
    decisiones.value = { ...decisiones.value, [detalleId]: !decisiones.value[detalleId] }
  }

  /** Acciones masivas: actúan sobre lo visible (todo el pedido si no hay filtro). */
  function aplicarAccion(accion) {
    if (!editable.value || enviando.value) return
    decisiones.value = aplicarAccionRapida(visibles.value, decisiones.value, accion)
  }

  // --- Escrituras ----------------------------------------------------------------
  /**
   * Consigna (409): el pedido cambió mientras se revisaba. Se informa y se
   * recarga la versión vigente, descartando los cambios locales (ya no valen).
   */
  async function manejarFallo(e) {
    if (e?.status === 409) {
      await cargar() // cargar() limpia `error`...
      if (!error.value) error.value = e // ...y luego se muestra el conflicto
      return
    }
    error.value = e
  }

  /** Confirma la autorización (o su corrección). Devuelve true si se guardó. */
  async function guardarAutorizacion() {
    if (!puedeConfirmar.value) return false
    enviando.value = true
    error.value = null
    exito.value = ''
    try {
      const actualizado = await api.resolverPedido(
        pedido.value.id,
        pedido.value.fecha_modificacion, // la versión que el usuario estuvo viendo
        armarSolicitudesParaApi(solicitudes.value, decisiones.value),
      )
      // Se reemplaza TODO por lo que devuelve la API: los totales autorizados
      // los calcula el servidor, el cliente no los sobrescribe.
      aplicarPedido(actualizado)
      exito.value = modo.value === MODO.CORRECCION
        ? 'Autorización corregida. Quedó registrada con tu usuario, fecha y hora.'
        : 'Pedido autorizado correctamente.'
      return true
    } catch (e) {
      await manejarFallo(e)
      return false
    } finally {
      enviando.value = false
    }
  }

  /** Rechaza el pedido completo con motivo obligatorio. Devuelve true si se rechazó. */
  async function rechazar(motivo) {
    if (!puedeRechazar.value) return false
    enviando.value = true
    error.value = null
    exito.value = ''
    try {
      aplicarPedido(await api.rechazarPedido(pedido.value.id, motivo))
      exito.value = 'Pedido rechazado. El motivo quedó registrado.'
      return true
    } catch (e) {
      await manejarFallo(e)
      return false
    } finally {
      enviando.value = false
    }
  }

  return {
    pedido, decisiones, filtroComida, cargando, enviando, error, exito,
    modo, editable, solicitudes, comidas, visibles, cambios, totalesVista,
    puedeConfirmar, puedeRechazar,
    cargar, alternar, aplicarAccion, guardarAutorizacion, rechazar, ACCION,
  }
}
