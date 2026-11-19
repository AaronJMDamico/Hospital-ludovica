<script setup>
/** Presenta indicadores y gráficos agregados para el Servicio de Alimentación. */
import { computed, onMounted, reactive, ref } from 'vue'
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  ArcElement,
  Tooltip,
} from 'chart.js'
import { Bar, Doughnut, Line } from 'vue-chartjs'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import { descargarBlob } from '@/services/download'
import {
  descargarResumenAutorizaciones,
  descargarResumenEntregas,
  descargarResumenPedidos,
  obtenerCatalogosReportes,
  obtenerResumenAutorizaciones,
  obtenerResumenEntregas,
  obtenerResumenPedidos,
} from '@/services/summaries'

ChartJS.register(
  ArcElement,
  BarElement,
  CategoryScale,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  Tooltip,
)

const filtros = reactive({
  fechaInicio: '',
  fechaFin: '',
  sector: '',
  comida: '',
  menu: '',
  estado: '',
  condicion: 'todas',
  periodo: 'dia',
})
const sectores = ref([])
const menus = ref([])
const comidas = ref([])
const reportes = ref(null)
const cargando = ref(false)
const errorCarga = ref(null)
const errorCatalogos = ref(null)
const errorDescarga = ref(null)
const exportando = ref('')

const filtrosApi = computed(() => ({
  fecha_inicio: filtros.fechaInicio,
  fecha_fin: filtros.fechaFin,
  sector_id: filtros.sector,
  tipo_comida_id: filtros.comida,
  tipo_menu_id: filtros.menu,
  estado: filtros.estado,
  condicion: filtros.condicion,
  agrupar: [filtros.periodo, 'sector', 'tipo_menu', 'tipo_comida'],
}))

const totales = computed(() => {
  const pedidos = reportes.value?.pedidos?.totales ?? {}
  const autorizaciones = reportes.value?.autorizaciones?.totales ?? {}
  const entregas = reportes.value?.entregas?.totales ?? {}
  return {
    pedidas: pedidos.pedidas ?? 0,
    autorizadas: autorizaciones.autorizadas ?? 0,
    entregadas: entregas.entregadas ?? 0,
    pendientes: entregas.diferencia ?? 0,
  }
})

const condicionRows = computed(() => {
  const resumen = reportes.value?.autorizaciones
  const bloques = resumen?.totales_por_condicion
  if (!bloques) return [{ nombre: filtros.condicion, ...resumen?.totales }]
  return [
    ['regular', 'Regular'],
    ['excepcion', 'Excepción'],
    ['residentes', 'Residentes'],
  ].map(([clave, nombre]) => ({ nombre, ...bloques[clave]?.totales }))
})

const kpisCondicion = computed(() => {
  const bloques = reportes.value?.pedidos?.totales_por_condicion ?? {}
  return {
    regular: bloques.regular?.totales?.pedidas ?? 0,
    excepcion: bloques.excepcion?.totales?.pedidas ?? 0,
    residentes: bloques.residentes?.totales?.pedidas ?? 0,
  }
})

const desvioPedidoAutorizado = computed(
  () => reportes.value?.autorizaciones?.totales?.diferencia ?? 0,
)

const graficos = computed(() => reportes.value?.autorizaciones?.graficos ?? {})
const sectoresChart = computed(() => graficos.value.sector ?? [])
const menusChart = computed(() => graficos.value.menu ?? [])
const comidasChart = computed(() => graficos.value.comida ?? [])
const temporalChart = computed(() => graficos.value.temporal ?? [])
const dimensionTemporal = computed(() => filtros.periodo)

const kpis = computed(() => [
  ['Pedidas', totales.value.pedidas, 'text-blue-700'],
  ['Regulares', kpisCondicion.value.regular, 'text-blue-700'],
  ['Excepciones', kpisCondicion.value.excepcion, 'text-orange-700'],
  ['Residentes', kpisCondicion.value.residentes, 'text-cyan-700'],
  ['Autorizadas', totales.value.autorizadas, 'text-emerald-700'],
  ['Entregadas', totales.value.entregadas, 'text-violet-700'],
  ['Desvío pedido vs. autorizado', desvioPedidoAutorizado.value, 'text-amber-700'],
  ['Desvío autorizado vs. entregado', totales.value.pendientes, 'text-amber-700'],
])

/** Presenta el nombre de una dimensión agregada devuelta por la API. */
function nombreGrupo(fila, dimension) {
  const grupo = fila.grupo?.[dimension]
  return typeof grupo === 'object' ? grupo.nombre : grupo ?? 'Sin dato'
}

/** Formatea las etiquetas temporales según el período seleccionado. */
function nombrePeriodo(fila) {
  const dimensionesTemporales = ['dia', 'semana', 'mes']
  const clave = dimensionesTemporales.find((dimension) => fila.grupo?.[dimension] !== undefined)
  const valor = clave ? nombreGrupo(fila, clave) : 'Sin dato'
  if (!/^\d{4}-\d{2}-\d{2}$/.test(valor)) return valor
  const [anio, mes, dia] = valor.split('-')
  if (dimensionTemporal.value === 'mes') return `${mes}/${anio}`
  return `${dia}/${mes}/${anio}`
}

/** Convierte una serie agregada de la API al formato de Chart.js. */
function datosPorDimension(filas, dimension) {
  return {
    labels: filas.map((fila) => dimension === dimensionTemporal.value ? nombrePeriodo(fila) : nombreGrupo(fila, dimension)),
    datasets: [
      { label: 'Pedidas', data: filas.map((fila) => fila.pedidas ?? 0), backgroundColor: '#2563eb' },
      { label: 'Autorizadas', data: filas.map((fila) => fila.autorizadas ?? 0), backgroundColor: '#059669' },
      { label: 'Entregadas', data: filas.map((fila) => fila.entregadas ?? 0), backgroundColor: '#7c3aed' },
    ],
  }
}

/** Convierte una dimensión agregada en una dona de comidas pedidas. */
function datosDona(filas, dimension) {
  return {
    labels: filas.map((fila) => nombreGrupo(fila, dimension)),
    datasets: [{
      label: 'Pedidas',
      data: filas.map((fila) => fila.pedidas ?? 0),
      backgroundColor: ['#2563eb', '#10b981', '#8b5cf6', '#f59e0b', '#ef4444'],
    }],
  }
}

const circuitoChart = computed(() => ({
  labels: ['Circuito'],
  datasets: [
    { label: 'Pedidas', data: [totales.value.pedidas], backgroundColor: '#2563eb' },
    { label: 'Autorizadas', data: [totales.value.autorizadas], backgroundColor: '#059669' },
    { label: 'Entregadas', data: [totales.value.entregadas], backgroundColor: '#7c3aed' },
  ],
}))
const sectoresChartData = computed(() => datosDona(sectoresChart.value, 'sector'))
const menusChartData = computed(() => datosDona(menusChart.value, 'tipo_menu'))
const comidasChartData = computed(() => datosDona(comidasChart.value, 'comida'))
const temporalChartData = computed(() => datosPorDimension(temporalChart.value, dimensionTemporal.value))
const opcionesBarras = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, boxHeight: 10, padding: 10, font: { size: 11 } } } },
  scales: { x: { ticks: { maxRotation: 0, font: { size: 10 } } }, y: { beginAtZero: true, ticks: { precision: 0, font: { size: 10 } } } },
}
const opcionesDona = {
  responsive: true,
  maintainAspectRatio: false,
  cutout: '55%',
  plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, boxHeight: 10, padding: 8, font: { size: 11 } } } },
}
const opcionesLinea = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, boxHeight: 10, padding: 10, font: { size: 11 } } } },
  scales: {
    x: { ticks: { maxRotation: 45, minRotation: 45, font: { size: 10 } } },
    y: { beginAtZero: true, ticks: { precision: 0, font: { size: 10 } } },
  },
}

/** Devuelve una fecha local sin desplazar el día por zona horaria. */
function fechaPredeterminada(diasAtras = 0) {
  const fecha = new Date()
  fecha.setDate(fecha.getDate() - diasAtras)
  return [fecha.getFullYear(), String(fecha.getMonth() + 1).padStart(2, '0'), String(fecha.getDate()).padStart(2, '0')].join('-')
}

/** Carga los catálogos usados por los filtros. */
async function cargarCatalogos() {
  errorCatalogos.value = null
  try {
    const [sectoresRespuesta, menusRespuesta, comidasRespuesta] =
      await obtenerCatalogosReportes()
    sectores.value = sectoresRespuesta.items ?? []
    menus.value = menusRespuesta.items ?? []
    comidas.value = comidasRespuesta.items ?? []
  } catch (error) {
    errorCatalogos.value = error
  }
}

/** Consulta únicamente resúmenes agregados; nunca descarga el detalle nominal. */
async function cargarReportes() {
  errorCarga.value = null
  if (!filtros.fechaInicio || !filtros.fechaFin) {
    errorCarga.value = { mensaje: 'Indicá una fecha de inicio y una fecha de fin.' }
    return
  }
  cargando.value = true
  try {
    const parametros = filtrosApi.value
    const [pedidos, autorizaciones, entregas] = await Promise.all([
      obtenerResumenPedidos(parametros),
      obtenerResumenAutorizaciones(parametros),
      obtenerResumenEntregas(parametros),
    ])
    reportes.value = { pedidos, autorizaciones, entregas }
  } catch (error) {
    reportes.value = null
    errorCarga.value = error
  } finally {
    cargando.value = false
  }
}

/** Descarga el resumen seleccionado respetando el formulario actual. */
async function exportar(tipo) {
  exportando.value = tipo
  errorDescarga.value = null
  try {
    const descargas = {
      pedidos: descargarResumenPedidos,
      autorizaciones: descargarResumenAutorizaciones,
      entregas: descargarResumenEntregas,
    }
    const blob = await descargas[tipo](filtrosApi.value)
    descargarBlob(blob, `reporte_${tipo}.csv`)
  } catch (error) {
    errorDescarga.value = error
  } finally {
    exportando.value = ''
  }
}

onMounted(() => {
  filtros.fechaInicio = fechaPredeterminada(6)
  filtros.fechaFin = fechaPredeterminada()
  void cargarCatalogos()
  void cargarReportes()
})
</script>

<template>
  <section class="mx-auto max-w-7xl" aria-labelledby="titulo-reportes">
    <header class="mb-6">
      <p class="m-0 text-sm font-semibold uppercase tracking-wide text-blue-800">Servicio de Alimentación</p>
      <h1 id="titulo-reportes" class="mb-1 mt-2 text-3xl font-bold text-slate-900">Reportes y estadísticas</h1>
      <p class="m-0 text-slate-600">Consultá el circuito completo de comidas con totales calculados por el servidor.</p>
    </header>

    <ApiErrorNotice :error="errorCatalogos" :accion-reintentar="cargarCatalogos" siempre-reintentar />
    <ApiErrorNotice :error="errorDescarga" />

    <form class="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6" @submit.prevent="cargarReportes">
      <label class="text-sm font-medium text-slate-900">Desde<input v-model="filtros.fechaInicio" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" type="date" required></label>
      <label class="text-sm font-medium text-slate-900">Hasta<input v-model="filtros.fechaFin" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" type="date" required></label>
      <label class="text-sm font-medium text-slate-900">Sector<select v-model="filtros.sector" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"><option value="">Todos</option><option v-for="sector in sectores" :key="sector.id" :value="String(sector.id)">{{ sector.nombre }}</option></select></label>
      <label class="text-sm font-medium text-slate-900">Comida<select v-model="filtros.comida" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"><option value="">Todas</option><option v-for="comida in comidas" :key="comida.id" :value="String(comida.id)">{{ comida.nombre }}</option></select></label>
      <label class="text-sm font-medium text-slate-900">Menú<select v-model="filtros.menu" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"><option value="">Todos</option><option v-for="menu in menus" :key="menu.id" :value="String(menu.id)">{{ menu.nombre }}</option></select></label>
      <label class="text-sm font-medium text-slate-900">Estado<select v-model="filtros.estado" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"><option value="">Todos</option><option value="Confirmado">Confirmado</option><option value="Autorizado">Autorizado</option><option value="Rechazado">Rechazado</option></select></label>
      <label class="text-sm font-medium text-slate-900">Condición<select v-model="filtros.condicion" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"><option value="todas">Todas</option><option value="regular">Regular</option><option value="excepcion">Excepción</option></select></label>
      <label class="text-sm font-medium text-slate-900">Agrupar evolución<select v-model="filtros.periodo" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"><option value="dia">Día</option><option value="semana">Semana</option><option value="mes">Mes</option></select></label>
      <button class="min-h-11 cursor-pointer rounded-lg bg-blue-700 px-4 py-2 font-semibold text-white hover:bg-blue-800 disabled:opacity-60 md:col-span-3 lg:col-span-6" type="submit" :disabled="cargando">{{ cargando ? 'Consultando…' : 'Aplicar filtros' }}</button>
    </form>

    <ApiErrorNotice class="mt-4" :error="errorCarga" :accion-reintentar="cargarReportes" siempre-reintentar />

    <div v-if="cargando" class="mt-5 flex min-h-28 items-center justify-center rounded-xl border border-blue-100 bg-blue-50 text-blue-800" role="status" aria-live="polite">
      <span class="inline-flex items-center gap-2 font-semibold"><span class="h-5 w-5 animate-spin rounded-full border-2 border-blue-700 border-t-transparent" aria-hidden="true"></span>Cargando reportes…</span>
    </div>

    <template v-if="reportes">
      <section class="mt-5 grid gap-3 sm:grid-cols-2 md:grid-cols-2 lg:grid-cols-4" aria-label="Indicadores del período">
        <article v-for="indicador in kpis" :key="indicador[0]" class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"><p class="m-0 text-sm text-slate-500">{{ indicador[0] }}</p><p class="mb-0 mt-1 text-2xl font-bold" :class="indicador[2]">{{ indicador[1] }}</p></article>
      </section>

      <section class="mt-5 grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-2" aria-label="Gráficos de reportes">
        <article class="min-w-0 rounded-xl border border-slate-200 bg-white p-3 shadow-sm md:p-5">
          <h2 class="m-0 text-lg font-bold text-slate-900">Comparativo del circuito</h2>
          <div class="mt-5 h-44 min-w-0 max-w-full overflow-hidden md:h-48"><Bar :data="circuitoChart" :options="opcionesBarras" /></div>
          <div class="mt-5 overflow-x-auto">
            <table class="min-w-[28rem] w-full text-sm"><tbody><tr v-for="fila in condicionRows" :key="fila.nombre" class="border-t border-slate-100"><th class="py-2 text-left font-medium">{{ fila.nombre }}</th><td class="py-2 text-right">{{ fila.pedidas ?? 0 }} pedidas · {{ fila.autorizadas ?? 0 }} autorizadas · {{ fila.entregadas ?? 0 }} entregadas</td></tr></tbody></table>
          </div>
        </article>

        <article class="min-w-0 rounded-xl border border-slate-200 bg-white p-3 shadow-sm md:p-5">
          <h2 class="m-0 text-lg font-bold text-slate-900">Distribución por sector</h2>
          <div v-if="sectoresChart.length" class="mt-4 h-48 min-w-0 max-w-full overflow-hidden md:h-56"><Doughnut :data="sectoresChartData" :options="opcionesDona" /></div>
          <p v-else class="mt-4 rounded-lg bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">No hay datos por sector para los filtros seleccionados.</p>
          <div class="mt-4 overflow-x-auto">
            <table v-if="sectoresChart.length" class="min-w-[24rem] w-full text-sm"><thead><tr class="border-b border-slate-200 text-left text-sm uppercase text-slate-500"><th class="py-2">Sector</th><th class="py-2 text-right">Pedidas</th><th class="py-2 text-right">Entregadas</th></tr></thead><tbody><tr v-for="dato in sectoresChart" :key="`sector-${nombreGrupo(dato, 'sector')}`" class="border-t border-slate-100"><th class="py-2 text-left font-medium">{{ nombreGrupo(dato, 'sector') }}</th><td class="py-2 text-right">{{ dato.pedidas }}</td><td class="py-2 text-right">{{ dato.entregadas }}</td></tr></tbody></table>
          </div>
        </article>

        <article class="min-w-0 rounded-xl border border-slate-200 bg-white p-3 shadow-sm md:p-5">
          <h2 class="m-0 text-lg font-bold text-slate-900">Distribución por tipo de menú</h2>
          <div v-if="menusChart.length" class="mt-4 h-48 min-w-0 max-w-full overflow-hidden md:h-56"><Doughnut :data="menusChartData" :options="opcionesDona" /></div>
          <p v-else class="mt-4 rounded-lg bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">No hay datos por tipo de menú para los filtros seleccionados.</p>
          <div class="mt-4 overflow-x-auto">
            <table v-if="menusChart.length" class="min-w-[24rem] w-full text-sm"><thead><tr class="border-b border-slate-200 text-left text-sm uppercase text-slate-500"><th class="py-2">Menú</th><th class="py-2 text-right">Pedidas</th><th class="py-2 text-right">Entregadas</th></tr></thead><tbody><tr v-for="dato in menusChart" :key="`menu-${nombreGrupo(dato, 'tipo_menu')}`" class="border-t border-slate-100"><th class="py-2 text-left font-medium">{{ nombreGrupo(dato, 'tipo_menu') }}</th><td class="py-2 text-right">{{ dato.pedidas }}</td><td class="py-2 text-right">{{ dato.entregadas }}</td></tr></tbody></table>
          </div>
        </article>

        <article class="min-w-0 rounded-xl border border-slate-200 bg-white p-3 shadow-sm md:p-5">
          <h2 class="m-0 text-lg font-bold text-slate-900">Distribución por tipo de comida</h2>
          <div v-if="comidasChart.length" class="mt-4 h-48 min-w-0 max-w-full overflow-hidden md:h-56"><Doughnut :data="comidasChartData" :options="opcionesDona" /></div>
          <p v-else class="mt-4 rounded-lg bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">No hay datos por tipo de comida para los filtros seleccionados.</p>
          <div class="mt-4 overflow-x-auto">
            <table v-if="comidasChart.length" class="min-w-[24rem] w-full text-sm"><thead><tr class="border-b border-slate-200 text-left text-sm uppercase text-slate-500"><th class="py-2">Tipo de comida</th><th class="py-2 text-right">Pedidas</th><th class="py-2 text-right">Entregadas</th></tr></thead><tbody><tr v-for="dato in comidasChart" :key="`comida-${nombreGrupo(dato, 'comida')}`" class="border-t border-slate-100"><th class="py-2 text-left font-medium">{{ nombreGrupo(dato, 'comida') }}</th><td class="py-2 text-right">{{ dato.pedidas }}</td><td class="py-2 text-right">{{ dato.entregadas }}</td></tr></tbody></table>
          </div>
        </article>

        <article class="min-w-0 rounded-xl border border-slate-200 bg-white p-3 shadow-sm md:p-5">
          <h2 class="m-0 text-lg font-bold text-slate-900">Evolución por {{ filtros.periodo === 'dia' ? 'día' : filtros.periodo === 'semana' ? 'semana' : 'mes' }}</h2>
          <div v-if="temporalChart.length" class="mt-4 h-44 min-w-0 max-w-full overflow-hidden md:h-48"><Line :data="temporalChartData" :options="opcionesLinea" /></div>
          <p v-else class="mt-4 rounded-lg bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">No hay datos temporales para los filtros seleccionados.</p>
          <div class="mt-4 overflow-x-auto">
            <table v-if="temporalChart.length" class="min-w-[24rem] w-full text-sm"><thead><tr class="border-b border-slate-200 text-left text-sm uppercase text-slate-500"><th class="py-2">{{ filtros.periodo }}</th><th class="py-2 text-right">Pedidas</th><th class="py-2 text-right">Entregadas</th></tr></thead><tbody><tr v-for="dato in temporalChart" :key="`${filtros.periodo}-${nombreGrupo(dato, dimensionTemporal)}`" class="border-t border-slate-100"><th class="py-2 text-left font-medium">{{ nombrePeriodo(dato) }}</th><td class="py-2 text-right">{{ dato.pedidas }}</td><td class="py-2 text-right">{{ dato.entregadas }}</td></tr></tbody></table>
          </div>
        </article>
      </section>

      <section class="mt-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div class="flex flex-wrap items-center justify-between gap-3"><h2 class="m-0 text-lg font-bold text-slate-900">Exportar resultados</h2><div class="flex flex-wrap gap-2"><button v-for="tipo in [['pedidos', 'Pedidos'], ['autorizaciones', 'Autorizaciones'], ['entregas', 'Entregas']]" :key="tipo[0]" class="cursor-pointer rounded-lg border border-blue-700 px-3 py-2 text-sm font-semibold text-blue-800 hover:bg-blue-50 disabled:opacity-60" type="button" :disabled="Boolean(exportando)" @click="exportar(tipo[0])">{{ exportando === tipo[0] ? 'Preparando…' : `CSV ${tipo[1]}` }}</button></div></div>
        <p class="mb-0 mt-2 text-sm text-slate-500">La exportación usa exactamente las fechas, sector, comida, menú, estado, condición y agrupamiento seleccionados.</p>
      </section>
    </template>
  </section>
</template>
