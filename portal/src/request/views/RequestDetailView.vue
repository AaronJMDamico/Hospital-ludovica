<script setup>
/** Muestra el detalle de solo lectura de un pedido del sector del Jefe de Servicio. */
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import RequestDeleteDialog from '@/components/modal/RequestDeleteDialog.vue'
import RequestMealSection from '@/request/components/RequestMealSection.vue'
import RequestStatusBadge from '@/request/components/RequestStatusBadge.vue'
import RequestSummaryPanel from '@/request/components/RequestSummaryPanel.vue'
import {
  agruparItemsPorComida,
  construirResumenDetalle,
  esIdPedidoValido,
} from '@/request/detail'
import {
  evaluarModificacionPedido,
  formatearFecha,
  formatearFechaHora,
  obtenerDiaSemanaCorto,
} from '@/request/dates'
import { rutaEdicionPedido, rutaHistorialPedidos } from '@/request/routes'
import { useAuthStore } from '@/stores/auth'
import { useConfigurationStore } from '@/stores/configuration'
import { useRequestDetailStore } from '@/stores/requestDetail'
import { useRequestHistoryStore } from '@/stores/requestHistory'
import { eliminarPedido } from '@/services/requests'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const configurationStore = useConfigurationStore()
const detailStore = useRequestDetailStore()
const historyStore = useRequestHistoryStore()
const tituloRef = ref(null)
const ahora = ref(new Date())
const dialogoAbierto = ref(false)
const eliminando = ref(false)
const errorEliminacion = ref(null)
const botonEliminarRef = ref(null)
let temporizadorReloj = null

const idValido = computed(() => esIdPedidoValido(route.params.id))
const pedido = computed(() => detailStore.pedido)
const grupos = computed(() => agruparItemsPorComida(pedido.value?.items))
const resumen = computed(() => construirResumenDetalle(pedido.value))
const mostrarAutorizacion = computed(() => pedido.value?.estado === 'Autorizado')
const creadoEl = computed(() => formatearFechaHora(pedido.value?.fecha_creacion))
const modificadoEl = computed(() => formatearFechaHora(pedido.value?.fecha_modificacion))
const noEncontrado = computed(() => !idValido.value || detailStore.error?.status === 404)
const prohibido = computed(() => detailStore.error?.status === 403)
const errorComun = computed(() => noEncontrado.value || prohibido.value ? null : detailStore.error)
const elegibilidad = computed(() => evaluarModificacionPedido(
  pedido.value,
  ahora.value,
  configurationStore.configuracion ? configurationStore.horarioCorte : null,
))
const fechaLimite = computed(() => elegibilidad.value.limite
  ? formatearFechaHora(elegibilidad.value.limite.toISOString())
  : '')
const mensajeElegibilidad = computed(() => {
  if (elegibilidad.value.motivo === 'estado') {
    return 'Solo se pueden modificar o eliminar pedidos confirmados.'
  }
  if (elegibilidad.value.motivo === 'corte') {
    return `El horario de corte de este pedido venció el ${fechaLimite.value}.`
  }
  return fechaLimite.value
    ? `Podés modificarlo o eliminarlo hasta el ${fechaLimite.value}.`
    : ''
})
const mensajeConfirmacion = computed(() =>
  `Se eliminará el pedido del ${formatearFecha(pedido.value?.fecha_pedido)} con ${pedido.value?.items?.length ?? 0} solicitudes. Esta acción no se puede deshacer.`,
)
const titulo = computed(() => {
  const fecha = formatearFecha(pedido.value?.fecha_pedido)
  if (!fecha) return 'Detalle del pedido'
  const dia = obtenerDiaSemanaCorto(pedido.value.fecha_pedido)
  return dia ? `Pedido del ${dia} ${fecha}` : `Pedido del ${fecha}`
})

/** Consulta el pedido de la ruta y evita llamar a la API con identificadores inválidos. */
function cargarSegunRuta() {
  errorEliminacion.value = null
  if (!idValido.value) {
    detailStore.limpiar()
    return
  }
  void detailStore.cargar(Number(route.params.id))
}

/** Reintenta la consulta actual sin perder el identificador de la ruta. */
function reintentar() {
  return detailStore.reintentar()
}

/** Abre la confirmación y conserva el control que debe recuperar el foco. */
function abrirConfirmacion() {
  errorEliminacion.value = null
  botonEliminarRef.value = document.activeElement
  dialogoAbierto.value = true
}

/** Cierra el diálogo y devuelve el foco al botón de acción. */
function cerrarConfirmacion() {
  if (eliminando.value) return
  dialogoAbierto.value = false
  nextTick(() => botonEliminarRef.value?.focus())
}

/** Traduce fechas de error del servidor y recarga el detalle ante conflictos. */
async function presentarErrorEliminacion(error) {
  errorEliminacion.value = error
  if (error?.status === 409) {
    dialogoAbierto.value = false
    await nextTick()
    botonEliminarRef.value?.focus()
    await detailStore.cargar(detailStore.id, { forzar: true })
  } else if (error?.status === 400) {
    const fechas = error.detalles?.fechas
    if (Array.isArray(fechas)) {
      errorEliminacion.value = {
        ...error,
        fechasFormateadas: fechas.map((dato) => ({
          fecha: formatearFecha(dato.fecha) || dato.fecha,
          motivo: dato.motivo,
        })),
      }
    }
    dialogoAbierto.value = false
    await nextTick()
    botonEliminarRef.value?.focus()
  } else if ([403, 404].includes(error?.status)) {
    dialogoAbierto.value = false
    await nextTick()
    botonEliminarRef.value?.focus()
  }
}

/** Envía una sola baja y redirige al historial cuando el servidor confirma el 204. */
async function confirmarEliminacion() {
  if (eliminando.value || !pedido.value) return
  eliminando.value = true
  errorEliminacion.value = null
  const fechaEliminada = formatearFecha(pedido.value.fecha_pedido)
  try {
    await eliminarPedido(pedido.value.id)
    detailStore.limpiar()
    historyStore.invalidar()
    authStore.mostrarAviso(`Pedido del ${fechaEliminada} eliminado.`, 'success')
    dialogoAbierto.value = false
    await router.push(rutaHistorialPedidos())
  } catch (error) {
    await presentarErrorEliminacion(error)
  } finally {
    eliminando.value = false
  }
}

watch(() => route.params.id, cargarSegunRuta, { immediate: true })
watch(
  () => [detailStore.cargando, detailStore.pedido?.id, detailStore.error?.status, idValido.value],
  async () => {
    if (detailStore.cargando) return
    if (idValido.value && !detailStore.pedido && !detailStore.error) return
    await nextTick()
    tituloRef.value?.focus()
  },
  { immediate: true },
)
onMounted(() => {
  ahora.value = new Date()
  temporizadorReloj = setInterval(() => { ahora.value = new Date() }, 45000)
})
onUnmounted(() => {
  if (temporizadorReloj) clearInterval(temporizadorReloj)
  detailStore.cancelar()
})
</script>

<template>
  <main class="mx-auto grid w-full max-w-[1600px] gap-5 px-4 py-5 sm:px-6 lg:gap-6 lg:px-8">
    <div>
      <RouterLink :to="rutaHistorialPedidos()" class="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-xl px-1 text-sm font-semibold text-blue-800 hover:text-blue-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700">
        <svg class="size-4" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M16 10H4m4-4-4 4 4 4" /></svg>
        Volver al historial
      </RouterLink>
    </div>

    <header class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <div class="grid gap-1">
        <p class="m-0 text-sm font-semibold tracking-wide text-blue-800">JEFE DE SERVICIO</p>
        <h1 ref="tituloRef" tabindex="-1" class="m-0 text-2xl font-bold text-slate-950 focus:outline-none sm:text-3xl">{{ titulo }}</h1>
      </div>
      <div v-if="pedido" class="flex flex-wrap items-center gap-3">
        <RequestStatusBadge :estado="pedido.estado" />
        <span class="inline-flex w-fit items-center rounded-full border border-blue-200 bg-blue-50 px-3.5 py-2 text-sm font-semibold text-blue-900">Sector: {{ pedido.sector?.nombre || '—' }}</span>
      </div>
      <dl v-if="creadoEl || modificadoEl" class="m-0 grid gap-2 text-sm text-slate-700 sm:grid-cols-2">
        <div v-if="creadoEl"><dt class="font-semibold text-slate-900">Creado</dt><dd class="m-0">{{ creadoEl }}</dd></div>
        <div v-if="modificadoEl"><dt class="font-semibold text-slate-900">Última modificación</dt><dd class="m-0">{{ modificadoEl }}</dd></div>
      </dl>
      <div v-if="pedido" class="grid gap-2 border-t border-slate-200 pt-4">
        <div class="flex flex-wrap gap-3">
          <RouterLink
            v-if="elegibilidad.permitido"
            :to="rutaEdicionPedido(pedido.id)"
            class="inline-flex min-h-11 cursor-pointer items-center justify-center rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
          >
            Editar pedido
          </RouterLink>
          <button
            v-else
            type="button"
            disabled
            class="inline-flex min-h-11 cursor-not-allowed items-center justify-center rounded-xl bg-slate-400 px-4 py-2 text-sm font-semibold text-white"
          >
            Editar pedido
          </button>
          <button ref="botonEliminarRef" type="button" :disabled="!elegibilidad.permitido || eliminando" :class="elegibilidad.permitido ? 'cursor-pointer bg-red-700 hover:bg-red-800' : 'cursor-not-allowed bg-red-300'" class="inline-flex min-h-11 items-center justify-center rounded-xl px-4 py-2 text-sm font-semibold text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-700 disabled:opacity-70" @click="abrirConfirmacion">Eliminar pedido</button>
        </div>
        <p v-if="mensajeElegibilidad" class="m-0 text-sm text-slate-700" role="status">{{ mensajeElegibilidad }}</p>
      </div>
    </header>

    <section v-if="detailStore.cargando" class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-live="polite"><LoadingSpinner etiqueta="Cargando pedido…" /></section>
    <section v-else-if="noEncontrado" class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" role="status" aria-labelledby="titulo-pedido-no-encontrado">
      <div class="grid gap-2"><h2 id="titulo-pedido-no-encontrado" class="m-0 text-xl font-bold text-slate-950">El pedido no existe</h2><p class="m-0 text-sm text-slate-700">{{ idValido ? 'Puede que se haya eliminado o que el enlace no sea correcto.' : 'El identificador del pedido no es válido.' }}</p></div>
      <RouterLink :to="rutaHistorialPedidos()" class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Volver al historial</RouterLink>
    </section>
    <section v-else-if="prohibido" class="grid gap-4 rounded-2xl border border-slate-200 bg-slate-50 p-5 shadow-sm sm:p-6" role="alert" aria-labelledby="titulo-pedido-prohibido">
      <div class="grid gap-2"><h2 id="titulo-pedido-prohibido" class="m-0 text-xl font-bold">Acceso denegado</h2><p class="m-0 text-sm font-medium">{{ detailStore.error?.message || 'No tenés permiso para consultar este pedido.' }}</p></div>
      <RouterLink :to="rutaHistorialPedidos()" class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Volver al historial</RouterLink>
    </section>
    <template v-else-if="pedido">
      <BaseAlert v-if="errorEliminacion && [400, 403, 404, 409].includes(errorEliminacion.status)" variant="error" title="No se pudo eliminar el pedido" role="alert">
        <p class="m-0 text-sm">{{ errorEliminacion.message || errorEliminacion.mensaje }}</p>
        <ul v-if="errorEliminacion.fechasFormateadas?.length" class="my-2 list-disc pl-5 text-sm">
          <li v-for="dato in errorEliminacion.fechasFormateadas" :key="`${dato.fecha}-${dato.motivo}`">{{ dato.fecha }}: {{ dato.motivo }}</li>
        </ul>
        <RouterLink v-if="[403, 404].includes(errorEliminacion.status)" :to="rutaHistorialPedidos()" class="inline-flex min-h-11 cursor-pointer items-center text-sm font-semibold text-blue-800 underline">Volver al historial</RouterLink>
      </BaseAlert>
      <ApiErrorNotice v-else-if="errorEliminacion" :error="errorEliminacion" />      <section v-if="pedido.estado === 'Rechazado'" class="grid gap-2 rounded-2xl border border-red-200 bg-red-50 p-5 text-red-900 shadow-sm sm:p-6" role="status" aria-labelledby="titulo-pedido-rechazado"><h2 id="titulo-pedido-rechazado" class="m-0 text-xl font-bold">Pedido rechazado</h2><p class="m-0 text-sm font-medium">{{ pedido.motivo_rechazo || 'No se informó un motivo de rechazo.' }}</p></section>
      <RequestSummaryPanel :resumen="resumen" />
      <div v-if="grupos.length" class="grid gap-5"><RequestMealSection v-for="grupo in grupos" :key="grupo.comida" :comida="grupo.comida" :solicitudes="grupo.solicitudes" :mostrar-autorizacion="mostrarAutorizacion" /></div>
      <section v-else class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" role="status"><p class="m-0 text-sm text-slate-700">Este pedido no tiene solicitudes registradas.</p></section>
    </template>
    <ApiErrorNotice v-else-if="errorComun" :error="errorComun" :accion-reintentar="reintentar" siempre-reintentar />
    <RequestDeleteDialog :abierto="dialogoAbierto" :mensaje="mensajeConfirmacion" :cargando="eliminando" @cancelar="cerrarConfirmacion" @confirmar="confirmarEliminacion" />
  </main>
</template>
