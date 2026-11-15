<script setup>
/** Muestra el detalle de solo lectura de un pedido del sector del Jefe de Servicio. */
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import RequestMealSection from '@/request/components/RequestMealSection.vue'
import RequestStatusBadge from '@/request/components/RequestStatusBadge.vue'
import RequestSummaryPanel from '@/request/components/RequestSummaryPanel.vue'
import {
  agruparItemsPorComida,
  construirResumenDetalle,
  esIdPedidoValido,
} from '@/request/detail'
import { formatearFecha, formatearFechaHora, obtenerDiaSemanaCorto } from '@/request/dates'
import { rutaHistorialPedidos } from '@/request/routes'
import { useRequestDetailStore } from '@/stores/requestDetail'

const route = useRoute()
const detailStore = useRequestDetailStore()
const tituloRef = ref(null)

const idValido = computed(() => esIdPedidoValido(route.params.id))
const pedido = computed(() => detailStore.pedido)
const grupos = computed(() => agruparItemsPorComida(pedido.value?.items))
const resumen = computed(() => construirResumenDetalle(pedido.value))
const mostrarAutorizacion = computed(() => pedido.value?.estado === 'Autorizado')
const creadoEl = computed(() => formatearFechaHora(pedido.value?.fecha_creacion))
const modificadoEl = computed(() => formatearFechaHora(pedido.value?.fecha_modificacion))
const noEncontrado = computed(() => !idValido.value || detailStore.error?.status === 404)
const prohibido = computed(() => detailStore.error?.status === 403)
const errorComun = computed(() =>
  noEncontrado.value || prohibido.value ? null : detailStore.error,
)
const titulo = computed(() => {
  const fecha = formatearFecha(pedido.value?.fecha_pedido)
  if (!fecha) return 'Detalle del pedido'
  const dia = obtenerDiaSemanaCorto(pedido.value.fecha_pedido)
  return dia ? `Pedido del ${dia} ${fecha}` : `Pedido del ${fecha}`
})

/** Consulta el pedido de la ruta y evita llamar a la API con identificadores inválidos. */
function cargarSegunRuta() {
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

watch(() => route.params.id, cargarSegunRuta, { immediate: true })

// El foco se mueve al título cuando termina la carga o cuando se informa un error.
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

onUnmounted(() => {
  detailStore.cancelar()
})
</script>

<template>
  <main class="mx-auto grid w-full max-w-[1600px] gap-5 px-4 py-5 sm:px-6 lg:gap-6 lg:px-8">
    <div>
      <RouterLink
        :to="rutaHistorialPedidos()"
        class="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-xl px-1 text-sm font-semibold text-blue-800 hover:text-blue-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
      >
        <svg
          class="size-4"
          viewBox="0 0 20 20"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          aria-hidden="true"
        >
          <path stroke-linecap="round" stroke-linejoin="round" d="M16 10H4m4-4-4 4 4 4" />
        </svg>
        Volver al historial
      </RouterLink>
    </div>

    <header class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <div class="grid gap-1">
        <p class="m-0 text-sm font-semibold tracking-wide text-blue-800">JEFE DE SERVICIO</p>
        <h1
          ref="tituloRef"
          tabindex="-1"
          class="m-0 text-2xl font-bold text-slate-950 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 sm:text-3xl"
        >
          {{ titulo }}
        </h1>
      </div>

      <div v-if="pedido" class="flex flex-wrap items-center gap-3">
        <RequestStatusBadge :estado="pedido.estado" />
        <span
          class="inline-flex w-fit items-center rounded-full border border-blue-200 bg-blue-50 px-3.5 py-2 text-sm font-semibold text-blue-900"
        >
          Sector: {{ pedido.sector?.nombre || '—' }}
        </span>
      </div>

      <dl v-if="creadoEl || modificadoEl" class="m-0 grid gap-2 text-sm text-slate-700 sm:grid-cols-2">
        <div v-if="creadoEl">
          <dt class="font-semibold text-slate-900">Creado</dt>
          <dd class="m-0">{{ creadoEl }}</dd>
        </div>
        <div v-if="modificadoEl">
          <dt class="font-semibold text-slate-900">Última modificación</dt>
          <dd class="m-0">{{ modificadoEl }}</dd>
        </div>
      </dl>
    </header>

    <section
      v-if="detailStore.cargando"
      class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
      aria-live="polite"
    >
      <LoadingSpinner etiqueta="Cargando pedido…" />
    </section>

    <section
      v-else-if="noEncontrado"
      class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
      role="status"
      aria-labelledby="titulo-pedido-no-encontrado"
    >
      <div class="grid gap-2">
        <h2 id="titulo-pedido-no-encontrado" class="m-0 text-xl font-bold text-slate-950">
          El pedido no existe
        </h2>
        <p class="m-0 text-sm text-slate-700">
          {{
            idValido
              ? 'Puede que se haya eliminado o que el enlace no sea correcto.'
              : 'El identificador del pedido no es válido.'
          }}
        </p>
      </div>
      <RouterLink
        :to="rutaHistorialPedidos()"
        class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
      >
        Volver al historial
      </RouterLink>
    </section>

    <section
      v-else-if="prohibido"
      class="grid gap-4 rounded-2xl border border-amber-200 bg-amber-50 p-5 text-amber-950 shadow-sm sm:p-6"
      role="alert"
      aria-labelledby="titulo-pedido-prohibido"
    >
      <div class="grid gap-2">
        <h2 id="titulo-pedido-prohibido" class="m-0 text-xl font-bold">Acceso denegado</h2>
        <p class="m-0 text-sm font-medium">
          {{ detailStore.error?.message || 'No tenés permiso para consultar este pedido.' }}
        </p>
      </div>
      <RouterLink
        :to="rutaHistorialPedidos()"
        class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl bg-amber-900 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-950 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-900"
      >
        Volver al historial
      </RouterLink>
    </section>

    <ApiErrorNotice
      v-else-if="errorComun"
      :error="errorComun"
      :accion-reintentar="reintentar"
      siempre-reintentar
    />

    <template v-else-if="pedido">
      <section
        v-if="pedido.estado === 'Rechazado'"
        class="grid gap-2 rounded-2xl border border-red-200 bg-red-50 p-5 text-red-900 shadow-sm sm:p-6"
        role="status"
        aria-labelledby="titulo-pedido-rechazado"
      >
        <h2 id="titulo-pedido-rechazado" class="m-0 text-xl font-bold">Pedido rechazado</h2>
        <p class="m-0 text-sm font-medium">
          {{ pedido.motivo_rechazo || 'No se informó un motivo de rechazo.' }}
        </p>
      </section>

      <RequestSummaryPanel :resumen="resumen" />

      <div v-if="grupos.length" class="grid gap-5">
        <RequestMealSection
          v-for="grupo in grupos"
          :key="grupo.comida"
          :comida="grupo.comida"
          :solicitudes="grupo.solicitudes"
          :mostrar-autorizacion="mostrarAutorizacion"
        />
      </div>
      <section
        v-else
        class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
        role="status"
      >
        <p class="m-0 text-sm text-slate-700">Este pedido no tiene solicitudes registradas.</p>
      </section>
    </template>
  </main>
</template>
