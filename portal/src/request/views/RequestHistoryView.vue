<script setup>
/** Consulta el historial paginado de pedidos del sector del Jefe de Servicio. */
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import { COMIDAS_PEDIDO } from '@/request/constants'
import {
  AVISO_HASTA_QUITADA,
  ERROR_RANGO_FECHAS,
  ajustarRangoFechas,
  obtenerVentanaPaginas,
  presentarErroresFiltros,
  rangoFechasDescendente,
  textoRangoHistorial,
} from '@/request/history'
import { rutaDetallePedido } from '@/request/routes'
import { formatearFecha, obtenerDiaSemanaCorto } from '@/request/dates'
import { useAuthStore } from '@/stores/auth'
import { useRequestHistoryStore } from '@/stores/requestHistory'
import { useRequestStore } from '@/stores/request'

const authStore = useAuthStore()
const historyStore = useRequestHistoryStore()
const requestStore = useRequestStore()
const tituloListadoRef = ref(null)
const listaRef = ref(null)
const esperandoFechas = ref(false)
const avisoHastaQuitada = ref(false)
let temporizadorFechas = null

const sectorNombre = computed(() => authStore.usuario?.sector?.nombre ?? '')
const rangoInvalido = computed(() =>
  rangoFechasDescendente(
    historyStore.filtros.fecha_inicio,
    historyStore.filtros.fecha_fin,
  ),
)
const erroresApi = computed(() =>
  historyStore.error?.status === 400
    ? presentarErroresFiltros(historyStore.error.detalles)
    : presentarErroresFiltros(null),
)
const mensajeFechaFin = computed(() => {
  if (avisoHastaQuitada.value) return AVISO_HASTA_QUITADA
  if (rangoInvalido.value) return ERROR_RANGO_FECHAS
  return erroresApi.value.campos.fecha_fin
})
const errorApiNotice = computed(() => {
  if (!historyStore.error) return null
  if (historyStore.error.status === 400 && historyStore.error.detalles) return null
  return historyStore.error
})
const totalPedidosPorEstado = computed(() => {
  const cantidades = new Map(
    (historyStore.resumen.por_estado ?? []).map((fila) => [fila.estado, fila.pedidos]),
  )
  return ['Confirmado', 'Autorizado', 'Rechazado'].map((estado) => ({
    estado,
    cantidad: Number(cantidades.get(estado)) || 0,
  }))
})
const totalSolicitudesPorComida = computed(() => {
  const cantidades = new Map(
    (historyStore.resumen.por_tipo_comida ?? []).map((fila) => [
      fila.tipo_comida,
      fila.solicitadas,
    ]),
  )
  return COMIDAS_PEDIDO.map((comida) => ({
    comida,
    cantidad: Number(cantidades.get(comida)) || 0,
  }))
})
const pedidosPresentados = computed(() =>
  historyStore.items.map((pedido) => ({
    ...pedido,
    fechaVisible: `${obtenerDiaSemanaCorto(pedido.fecha_pedido)} ${formatearFecha(pedido.fecha_pedido)}`,
    comidas: COMIDAS_PEDIDO.map((comida) => ({
      comida,
      cantidad:
        pedido.totales?.por_tipo_comida?.find((fila) => fila.tipo_comida === comida)?.solicitadas ?? 0,
    })),
    totalSolicitado: Number(pedido.totales?.solicitadas) || 0,
    totalAutorizado: pedido.totales?.autorizadas,
  })),
)
const ventanaPaginas = computed(() =>
  obtenerVentanaPaginas(historyStore.pagina, historyStore.paginas),
)
const textoRango = computed(() =>
  textoRangoHistorial(historyStore.pagina, historyStore.porPagina, historyStore.total),
)
const tieneFiltros = computed(() => historyStore.tieneFiltros)
const tieneFiltroComidaOMenu = computed(
  () => Boolean(historyStore.filtros.tipo_comida || historyStore.filtros.tipo_menu),
)
const menuTipos = computed(() => requestStore.tiposMenu)

/** Capitaliza la primera letra del nombre de menú solo al mostrarlo. */
function nombreMenu(nombre) {
  const texto = String(nombre ?? '')
  return texto ? texto.charAt(0).toLocaleUpperCase('es-AR') + texto.slice(1) : texto
}

/** Devuelve clases con texto e iconografía para el estado del pedido. */
function clasesEstado(estado) {
  const clases = {
    Confirmado: 'border-blue-200 bg-blue-50 text-blue-800',
    Autorizado: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    Rechazado: 'border-red-200 bg-red-50 text-red-800',
  }
  return clases[estado] ?? 'border-slate-200 bg-slate-50 text-slate-700'
}

/** Actualiza un filtro, ajusta el rango de fechas y carga sin repetir consultas.
 *
 * Al cambiar «Desde» a una fecha posterior a «Hasta», descarta «Hasta» y
 * habilita el aviso neutro. Cualquier cambio en las fechas oculta el aviso.
 *
 * @param {string} campo Nombre del filtro con el formato de la API.
 * @param {string} valor Nuevo valor elegido por el usuario.
 */
function aplicarFiltro(campo, valor) {
  const esFecha = campo === 'fecha_inicio' || campo === 'fecha_fin'
  const ajuste =
    campo === 'fecha_inicio' ? ajustarRangoFechas(valor, historyStore.filtros.fecha_fin) : null
  const nuevos = ajuste
    ? { fecha_inicio: valor, fecha_fin: ajuste.fechaFin }
    : { [campo]: valor }

  if (!historyStore.cambiarFiltros(nuevos)) return
  if (esFecha) avisoHastaQuitada.value = Boolean(ajuste?.aviso)
  if (temporizadorFechas) clearTimeout(temporizadorFechas)

  if (campo === 'fecha_inicio' || campo === 'fecha_fin') {
    esperandoFechas.value = false
    if (rangoInvalido.value) return
    esperandoFechas.value = true
    temporizadorFechas = setTimeout(() => {
      esperandoFechas.value = false
      void historyStore.cargar()
    }, 350)
    return
  }

  esperandoFechas.value = false
  if (!rangoInvalido.value) void historyStore.cargar()
}

/** Limpia filtros locales y desplaza el listado al primer resultado. */
async function limpiarFiltros() {
  if (temporizadorFechas) clearTimeout(temporizadorFechas)
  esperandoFechas.value = false
  avisoHastaQuitada.value = false
  await historyStore.limpiarFiltros()
}

/** Cambia de página y vuelve el foco y el scroll al título del listado. */
async function cambiarPagina(pagina) {
  if (typeof pagina !== 'number' || pagina === historyStore.pagina) return
  await historyStore.cambiarPagina(pagina)
  await nextTick()
  listaRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  tituloListadoRef.value?.focus()
}

/** Reintenta la consulta actual sin alterar filtros ni página. */
function reintentar() {
  return historyStore.reintentar()
}

onMounted(() => {
  void requestStore.cargarTiposMenu()
  if (!rangoInvalido.value) void historyStore.cargar()
})

onUnmounted(() => {
  if (temporizadorFechas) clearTimeout(temporizadorFechas)
  historyStore.cancelarConsulta()
})
</script>

<template>
  <main class="mx-auto grid w-full max-w-[1600px] gap-5 px-4 py-5 sm:px-6 lg:gap-6 lg:px-8">
    <header class="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center sm:justify-between sm:p-6">
      <div class="grid gap-1">
        <p class="m-0 text-sm font-semibold tracking-wide text-blue-800">JEFE DE SERVICIO</p>
        <h1 class="m-0 text-2xl font-bold text-slate-950 sm:text-3xl">Historial de pedidos</h1>
        <p class="m-0 text-sm text-slate-700">Consultá los pedidos actuales y anteriores de tu sector.</p>
      </div>
      <div class="flex flex-wrap items-center gap-3">
        <span
          v-if="sectorNombre"
          class="inline-flex w-fit items-center rounded-full border border-blue-200 bg-blue-50 px-3.5 py-2 text-sm font-semibold text-blue-900"
        >
          Sector: {{ sectorNombre }}
        </span>
        <RouterLink
          to="/pedidos"
          class="inline-flex min-h-11 cursor-pointer items-center justify-center rounded-xl border border-blue-200 bg-white px-4 text-sm font-semibold text-blue-800 transition-colors hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none"
        >
          Cargar pedido
        </RouterLink>
      </div>
    </header>

    <section class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="titulo-filtros">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 id="titulo-filtros" class="m-0 text-lg font-bold text-slate-950">Filtros</h2>
        <button
          type="button"
          class="inline-flex min-h-11 cursor-pointer items-center rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="!tieneFiltros || historyStore.cargando"
          @click="limpiarFiltros"
        >
          Limpiar filtros
        </button>
      </div>
      <form class="grid gap-4 sm:grid-cols-2 xl:grid-cols-5" novalidate @submit.prevent>
        <label class="grid content-start gap-1.5 text-sm font-medium text-slate-800">
          Desde
          <input
            :value="historyStore.filtros.fecha_inicio"
            type="date"
            class="min-h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 focus:outline-none"
            :aria-invalid="Boolean(erroresApi.campos.fecha_inicio)"
            aria-describedby="error-fecha-inicio"
            @change="aplicarFiltro('fecha_inicio', $event.target.value)"
          />
          <span id="error-fecha-inicio" class="text-sm font-normal text-red-800" aria-live="polite">
            {{ erroresApi.campos.fecha_inicio }}
          </span>
        </label>
        <label class="grid content-start gap-1.5 text-sm font-medium text-slate-800">
          Hasta
          <input
            :value="historyStore.filtros.fecha_fin"
            type="date"
            :min="historyStore.filtros.fecha_inicio || undefined"
            class="min-h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 focus:outline-none"
            :aria-invalid="Boolean(rangoInvalido || erroresApi.campos.fecha_fin)"
            aria-describedby="mensaje-fecha-fin"
            @change="aplicarFiltro('fecha_fin', $event.target.value)"
          />
          <span
            id="mensaje-fecha-fin"
            class="text-sm font-normal"
            :class="avisoHastaQuitada ? 'text-blue-800' : 'text-red-800'"
            aria-live="polite"
          >
            {{ mensajeFechaFin }}
          </span>
        </label>
        <label class="grid content-start gap-1.5 text-sm font-medium text-slate-800">
          Comida
          <select
            :value="historyStore.filtros.tipo_comida"
            class="min-h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 focus:outline-none"
            :aria-invalid="Boolean(erroresApi.campos.tipo_comida)"
            aria-describedby="error-tipo-comida"
            @change="aplicarFiltro('tipo_comida', $event.target.value)"
          >
            <option value="">Todas</option>
            <option v-for="comida in COMIDAS_PEDIDO" :key="comida" :value="comida">{{ comida }}</option>
          </select>
          <span id="error-tipo-comida" class="text-sm font-normal text-red-800" aria-live="polite">
            {{ erroresApi.campos.tipo_comida }}
          </span>
        </label>
        <label class="grid content-start gap-1.5 text-sm font-medium text-slate-800">
          Menú
          <select
            :value="historyStore.filtros.tipo_menu"
            class="min-h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 focus:outline-none"
            :aria-invalid="Boolean(erroresApi.campos.tipo_menu)"
            aria-describedby="error-tipo-menu"
            @change="aplicarFiltro('tipo_menu', $event.target.value)"
          >
            <option value="">Todos</option>
            <option v-for="tipo in menuTipos" :key="tipo.id" :value="tipo.id">
              {{ nombreMenu(tipo.nombre) }}
            </option>
          </select>
          <span id="error-tipo-menu" class="text-sm font-normal text-red-800" aria-live="polite">
            {{ erroresApi.campos.tipo_menu }}
          </span>
        </label>
        <label class="grid content-start gap-1.5 text-sm font-medium text-slate-800">
          Estado
          <select
            :value="historyStore.filtros.estado"
            class="min-h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-blue-500 focus:ring-2 focus:ring-blue-200 focus:outline-none"
            :aria-invalid="Boolean(erroresApi.campos.estado)"
            aria-describedby="error-estado"
            @change="aplicarFiltro('estado', $event.target.value)"
          >
            <option value="">Todos</option>
            <option value="Confirmado">Confirmado</option>
            <option value="Autorizado">Autorizado</option>
            <option value="Rechazado">Rechazado</option>
          </select>
          <span id="error-estado" class="text-sm font-normal text-red-800" aria-live="polite">
            {{ erroresApi.campos.estado }}
          </span>
        </label>
      </form>
      <ul v-if="erroresApi.otros.length" class="m-0 grid gap-1 rounded-xl bg-red-50 p-4 text-sm text-red-900" role="alert">
        <li v-for="(mensaje, indice) in erroresApi.otros" :key="`${indice}-${mensaje}`">{{ mensaje }}</li>
      </ul>
      <ApiErrorNotice
        v-if="errorApiNotice"
        :error="errorApiNotice"
        :accion-reintentar="reintentar"
        siempre-reintentar
      />
    </section>

    <section v-if="!rangoInvalido" class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="titulo-resumen">
      <div class="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="titulo-resumen" class="m-0 text-lg font-bold text-slate-950">Resumen del filtro</h2>
        <p class="m-0 text-sm text-slate-700">{{ historyStore.resumen.pedidos ?? 0 }} {{ historyStore.resumen.pedidos === 1 ? 'pedido' : 'pedidos' }}</p>
      </div>
      <div class="grid gap-4 lg:grid-cols-2">
        <div class="grid gap-2">
          <h3 class="m-0 text-sm font-semibold text-slate-800">Pedidos por estado</h3>
          <dl class="grid grid-cols-1 gap-2 min-[420px]:grid-cols-3">
            <div v-for="fila in totalPedidosPorEstado" :key="fila.estado" class="rounded-xl bg-slate-50 px-3 py-2">
              <dt class="text-sm text-slate-700">{{ fila.estado }}s</dt>
              <dd class="m-0 text-lg font-bold text-slate-950">{{ fila.cantidad }}</dd>
            </div>
          </dl>
        </div>
        <div class="grid gap-2">
          <h3 class="m-0 text-sm font-semibold text-slate-800">Solicitudes por comida</h3>
          <dl class="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <div v-for="fila in totalSolicitudesPorComida" :key="fila.comida" class="rounded-xl bg-slate-50 px-3 py-2">
              <dt class="text-sm text-slate-700">{{ fila.comida }}</dt>
              <dd class="m-0 text-lg font-bold text-slate-950">{{ fila.cantidad }}</dd>
            </div>
          </dl>
        </div>
      </div>
      <p
        v-if="tieneFiltroComidaOMenu"
        class="m-0 rounded-xl bg-blue-50 px-4 py-3 text-sm text-blue-900"
      >
        Con filtros de comida o menú, los totales cuentan solo las solicitudes que los cumplen.
      </p>
    </section>

    <section ref="listaRef" class="grid min-w-0 gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="titulo-listado" :aria-busy="historyStore.cargando || esperandoFechas">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 id="titulo-listado" ref="tituloListadoRef" tabindex="-1" class="m-0 text-lg font-bold text-slate-950 focus:outline-none">
          Pedidos del sector
        </h2>
      </div>

      <p v-if="rangoInvalido" class="m-0 text-sm text-slate-700">
        Los resultados se actualizarán cuando el rango de fechas sea válido.
      </p>

      <LoadingSpinner v-if="historyStore.cargando || esperandoFechas" etiqueta="Cargando pedidos…" />

      <div
        v-if="!rangoInvalido && pedidosPresentados.length"
        class="grid min-w-0 gap-4 transition-opacity duration-150 motion-reduce:transition-none"
        :class="historyStore.cargando || esperandoFechas ? 'opacity-50' : ''"
      >
        <div class="@container min-w-0">
          <div class="hidden overflow-hidden rounded-xl border border-slate-200 @4xl:block">
            <table class="w-full table-fixed border-collapse text-left text-sm">
              <colgroup>
                <col class="w-[18%]" /><col class="w-[15%]" /><col class="w-[10%]" />
                <col class="w-[12%]" /><col class="w-[30%]" /><col class="w-[15%]" />
              </colgroup>
              <thead class="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-700">
                <tr>
                  <th scope="col" class="px-3 py-3">Fecha</th>
                  <th scope="col" class="px-3 py-3">Estado</th>
                  <th scope="col" class="px-3 py-3">Pedidas</th>
                  <th scope="col" class="px-3 py-3">Autorizadas</th>
                  <th scope="col" class="px-3 py-3">Desglose pedido</th>
                  <th scope="col" class="px-3 py-3">Acción</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-200">
                <tr v-for="pedido in pedidosPresentados" :key="pedido.id" class="hover:bg-slate-50">
                  <td class="px-3 py-3 font-semibold text-slate-900">{{ pedido.fechaVisible }}</td>
                  <td class="px-3 py-3">
                    <span class="inline-flex min-h-8 items-center gap-1.5 rounded-full border px-2.5 text-sm font-semibold" :class="clasesEstado(pedido.estado)">
                      <svg v-if="pedido.estado === 'Autorizado'" class="size-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path fill-rule="evenodd" d="M16.704 5.29a1 1 0 0 1 .006 1.414l-7.2 7.26a1 1 0 0 1-1.42.003l-3.8-3.78a1 1 0 1 1 1.41-1.42l3.09 3.073 6.494-6.546a1 1 0 0 1 1.42-.004Z" clip-rule="evenodd" /></svg>
                      <svg v-else-if="pedido.estado === 'Rechazado'" class="size-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path d="M6.28 5.22a.75.75 0 0 0-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 1 0 1.06 1.06L10 11.06l3.72 3.72a.75.75 0 0 0 1.06-1.06L11.06 10l3.72-3.72a.75.75 0 0 0-1.06-1.06L10 8.94 6.28 5.22Z" /></svg>
                      <svg v-else class="size-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path d="M10 2.5a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15Zm3.28 5.78-3.75 4a.75.75 0 0 1-1.08.02l-1.75-1.75a.75.75 0 1 1 1.06-1.06l1.2 1.2 3.23-3.45a.75.75 0 0 1 1.09 1.04Z" /></svg>
                      {{ pedido.estado }}
                    </span>
                  </td>
                  <td class="px-3 py-3 text-slate-900">{{ pedido.totalSolicitado }}</td>
                  <td class="px-3 py-3 text-slate-900">
                    <span v-if="pedido.totalAutorizado !== null">{{ pedido.totalAutorizado }}</span>
                    <span v-else><span aria-hidden="true">—</span><span class="sr-only">pendiente de revisión</span></span>
                  </td>
                  <td class="px-3 py-3 text-sm leading-6 text-slate-800">
                    <span v-for="(fila, indice) in pedido.comidas" :key="fila.comida">
                      {{ fila.comida }}: {{ fila.cantidad }}<span v-if="indice < pedido.comidas.length - 1"> · </span>
                    </span>
                  </td>
                  <td class="px-3 py-3">
                    <RouterLink :to="rutaDetallePedido(pedido.id)" class="inline-flex min-h-11 cursor-pointer items-center rounded-lg px-2 font-semibold text-blue-800 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700">
                      Ver detalle
                    </RouterLink>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="grid gap-3 @4xl:hidden">
            <article v-for="pedido in pedidosPresentados" :key="pedido.id" class="grid gap-3 rounded-xl border border-slate-200 p-4">
              <div class="flex flex-wrap items-start justify-between gap-2">
                <h3 class="m-0 text-base font-bold text-slate-950">{{ pedido.fechaVisible }}</h3>
                <span class="inline-flex min-h-8 items-center gap-1.5 rounded-full border px-2.5 text-sm font-semibold" :class="clasesEstado(pedido.estado)">
                  <svg v-if="pedido.estado === 'Autorizado'" class="size-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path fill-rule="evenodd" d="M16.704 5.29a1 1 0 0 1 .006 1.414l-7.2 7.26a1 1 0 0 1-1.42.003l-3.8-3.78a1 1 0 1 1 1.41-1.42l3.09 3.073 6.494-6.546a1 1 0 0 1 1.42-.004Z" clip-rule="evenodd" /></svg>
                  <svg v-else-if="pedido.estado === 'Rechazado'" class="size-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path d="M6.28 5.22a.75.75 0 0 0-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 1 0 1.06 1.06L10 11.06l3.72 3.72a.75.75 0 0 0 1.06-1.06L11.06 10l3.72-3.72a.75.75 0 0 0-1.06-1.06L10 8.94 6.28 5.22Z" /></svg>
                  <svg v-else class="size-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path d="M10 2.5a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15Zm3.28 5.78-3.75 4a.75.75 0 0 1-1.08.02l-1.75-1.75a.75.75 0 1 1 1.06-1.06l1.2 1.2 3.23-3.45a.75.75 0 0 1 1.09 1.04Z" /></svg>
                  {{ pedido.estado }}
                </span>
              </div>
              <dl class="grid grid-cols-2 gap-x-3 gap-y-2 text-sm">
                <div><dt class="text-slate-700">Pedidas</dt><dd class="m-0 font-semibold text-slate-950">{{ pedido.totalSolicitado }}</dd></div>
                <div><dt class="text-slate-700">Autorizadas</dt><dd class="m-0 font-semibold text-slate-950"><span v-if="pedido.totalAutorizado !== null">{{ pedido.totalAutorizado }}</span><span v-else><span aria-hidden="true">—</span><span class="sr-only">pendiente de revisión</span></span></dd></div>
              </dl>
              <ul class="m-0 grid gap-1 text-sm text-slate-800 sm:grid-cols-2">
                <li v-for="fila in pedido.comidas" :key="fila.comida">{{ fila.comida }}: {{ fila.cantidad }}</li>
              </ul>
              <RouterLink :to="rutaDetallePedido(pedido.id)" class="inline-flex min-h-11 cursor-pointer items-center justify-center rounded-xl bg-blue-50 px-4 text-sm font-semibold text-blue-800 hover:bg-blue-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700">
                Ver detalle
              </RouterLink>
            </article>
          </div>
        </div>

        <nav v-if="pedidosPresentados.length" class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4" aria-label="Paginación del historial">
          <p class="m-0 text-sm text-slate-700">{{ textoRango }}</p>
          <div v-if="historyStore.paginas > 1" class="flex flex-wrap items-center gap-1">
            <button type="button" class="min-h-11 min-w-11 cursor-pointer rounded-lg px-3 text-sm font-semibold text-slate-800 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50" :disabled="historyStore.pagina <= 1 || historyStore.cargando" aria-label="Página anterior" @click="cambiarPagina(historyStore.pagina - 1)">Anterior</button>
            <template v-for="(numero, indice) in ventanaPaginas" :key="`${numero}-${indice}`">
              <span v-if="numero === '…'" class="px-2 text-slate-700" aria-hidden="true">…</span>
              <button v-else type="button" class="min-h-11 min-w-11 cursor-pointer rounded-lg px-3 text-sm font-semibold hover:bg-blue-50 disabled:cursor-not-allowed" :class="numero === historyStore.pagina ? 'bg-blue-700 text-white hover:bg-blue-800' : 'text-slate-800'" :aria-label="`Página ${numero}`" :aria-current="numero === historyStore.pagina ? 'page' : undefined" :disabled="numero === historyStore.pagina || historyStore.cargando" @click="cambiarPagina(numero)">{{ numero }}</button>
            </template>
            <button type="button" class="min-h-11 min-w-11 cursor-pointer rounded-lg px-3 text-sm font-semibold text-slate-800 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50" :disabled="historyStore.pagina >= historyStore.paginas || historyStore.cargando" aria-label="Página siguiente" @click="cambiarPagina(historyStore.pagina + 1)">Siguiente</button>
          </div>
        </nav>
      </div>

      <div v-else-if="!rangoInvalido && !historyStore.cargando && !esperandoFechas && !historyStore.error">
        <EmptyState
          v-if="tieneFiltros"
          titulo="No hay pedidos para los filtros elegidos"
          descripcion="Probá con otros valores o limpiá los filtros."
        >
          <button type="button" class="mt-3 inline-flex min-h-11 cursor-pointer items-center rounded-xl bg-blue-700 px-4 text-sm font-semibold text-white hover:bg-blue-800" @click="limpiarFiltros">
            Limpiar filtros
          </button>
        </EmptyState>
        <EmptyState
          v-else
          titulo="Todavía no hay pedidos registrados para tu sector"
          descripcion="Cuando registres un pedido, aparecerá en este historial."
        >
          <RouterLink to="/pedidos" class="mt-3 inline-flex min-h-11 cursor-pointer items-center rounded-xl bg-blue-700 px-4 text-sm font-semibold text-white hover:bg-blue-800">
            Cargar pedido
          </RouterLink>
        </EmptyState>
      </div>
    </section>
  </main>
</template>
