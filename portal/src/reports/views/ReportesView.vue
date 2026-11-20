<script setup>
/** Presenta indicadores y gráficos agregados para el Servicio de Alimentación. */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import { descargarBlob } from '@/services/download'
import ChartTableCard from '@/reports/components/ChartTableCard.vue'
import ExportPanel from '@/reports/components/ExportPanel.vue'
import KpiCards from '@/reports/components/KpiCards.vue'
import LoadingState from '@/reports/components/LoadingState.vue'
import ReportFilters from '@/reports/components/ReportFilters.vue'
import {
  descargarResumenAutorizaciones,
  descargarResumenEntregas,
  descargarResumenPedidos,
  obtenerCatalogosReportes,
  obtenerResumenAutorizaciones,
  obtenerResumenEntregas,
  obtenerResumenPedidos,
} from '@/services/summaries'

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
const filtrosListos = ref(false)
const filtrosAplicados = ref(null)
let temporizadorFiltros = null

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

const kpisCondicion = computed(() => {
  const bloques = reportes.value?.pedidos?.totales_por_condicion
  const condicionConsultada = reportes.value?.pedidos?.filtros?.condicion ?? filtros.condicion
  if (!bloques) {
    return {
      regular: condicionConsultada === 'regular' ? totales.value.pedidas : 0,
      excepcion: condicionConsultada === 'excepcion' ? totales.value.pedidas : 0,
      residentes: 0,
    }
  }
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

const sectoresRows = computed(() =>
  sectoresChart.value.map((fila) => ({
    label: nombreGrupo(fila, 'sector'),
    pedidas: fila.pedidas ?? 0,
    autorizadas: fila.autorizadas ?? 0,
    entregadas: fila.entregadas ?? 0,
  })),
)
const menusRows = computed(() =>
  menusChart.value.map((fila) => ({
    label: nombreGrupo(fila, 'tipo_menu'),
    pedidas: fila.pedidas ?? 0,
    autorizadas: fila.autorizadas ?? 0,
    entregadas: fila.entregadas ?? 0,
  })),
)
const comidasRows = computed(() =>
  comidasChart.value.map((fila) => ({
    label: nombreGrupo(fila, 'comida'),
    pedidas: fila.pedidas ?? 0,
    autorizadas: fila.autorizadas ?? 0,
    entregadas: fila.entregadas ?? 0,
  })),
)
const temporalRows = computed(() =>
  temporalChart.value.map((fila) => ({
    label: nombrePeriodo(fila),
    pedidas: fila.pedidas ?? 0,
    autorizadas: fila.autorizadas ?? 0,
    entregadas: fila.entregadas ?? 0,
  })),
)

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
  return typeof grupo === 'object' ? grupo.nombre : (grupo ?? 'Sin dato')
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
    labels: filas.map((fila) =>
      dimension === dimensionTemporal.value ? nombrePeriodo(fila) : nombreGrupo(fila, dimension),
    ),
    datasets: [
      {
        label: 'Pedidas',
        data: filas.map((fila) => fila.pedidas ?? 0),
        backgroundColor: '#2563eb',
      },
      {
        label: 'Autorizadas',
        data: filas.map((fila) => fila.autorizadas ?? 0),
        backgroundColor: '#059669',
      },
      {
        label: 'Entregadas',
        data: filas.map((fila) => fila.entregadas ?? 0),
        backgroundColor: '#7c3aed',
      },
    ],
  }
}

/** Convierte una dimensión agregada en una dona de comidas pedidas. */
function datosDona(filas, dimension) {
  return {
    labels: filas.map((fila) => nombreGrupo(fila, dimension)),
    datasets: [
      {
        label: 'Pedidas',
        data: filas.map((fila) => fila.pedidas ?? 0),
        backgroundColor: ['#2563eb', '#10b981', '#8b5cf6', '#f59e0b', '#ef4444'],
      },
    ],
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
const temporalChartData = computed(() =>
  datosPorDimension(temporalChart.value, dimensionTemporal.value),
)
const opcionesBarras = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      position: 'bottom',
      labels: { boxWidth: 12, boxHeight: 12, padding: 10, font: { size: 14 } },
    },
  },
  scales: {
    x: { ticks: { maxRotation: 0, font: { size: 14 } } },
    y: { beginAtZero: true, ticks: { precision: 0, font: { size: 14 } } },
  },
}
const opcionesDona = {
  responsive: true,
  maintainAspectRatio: false,
  cutout: '55%',
  plugins: {
    legend: {
      position: 'bottom',
      labels: { boxWidth: 12, boxHeight: 12, padding: 8, font: { size: 14 } },
    },
  },
}
const opcionesLinea = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      position: 'bottom',
      labels: { boxWidth: 12, boxHeight: 12, padding: 10, font: { size: 14 } },
    },
  },
  scales: {
    x: { ticks: { maxRotation: 45, minRotation: 45, font: { size: 14 } } },
    y: { beginAtZero: true, ticks: { precision: 0, font: { size: 14 } } },
  },
}

/** Devuelve una fecha local sin desplazar el día por zona horaria. */
function fechaPredeterminada(diasAtras = 0) {
  const fecha = new Date()
  fecha.setDate(fecha.getDate() - diasAtras)
  return [
    fecha.getFullYear(),
    String(fecha.getMonth() + 1).padStart(2, '0'),
    String(fecha.getDate()).padStart(2, '0'),
  ].join('-')
}

/** Carga los catálogos usados por los filtros. */
async function cargarCatalogos() {
  errorCatalogos.value = null
  try {
    const [sectoresRespuesta, menusRespuesta, comidasRespuesta] = await obtenerCatalogosReportes()
    sectores.value = sectoresRespuesta.items ?? []
    menus.value = menusRespuesta.items ?? []
    comidas.value = comidasRespuesta.items ?? []
  } catch (error) {
    errorCatalogos.value = error
  }
}

/** Sincroniza los cambios emitidos por el componente de filtros.
 *
 * @param {object} valores Nuevos valores del formulario.
 * @returns {void}
 */
function actualizarFiltros(valores) {
  Object.assign(filtros, valores)
}

/** Consulta únicamente resúmenes agregados; nunca descarga el detalle nominal. */
async function cargarReportes() {
  errorCarga.value = null
  if (!filtros.fechaInicio || !filtros.fechaFin) {
    errorCarga.value = { mensaje: 'Indicá una fecha de inicio y una fecha de fin.' }
    return
  }
  if (filtros.fechaFin < filtros.fechaInicio) {
    errorCarga.value = { mensaje: 'La fecha de inicio no puede ser posterior a la fecha de fin.' }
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
    filtrosAplicados.value = parametros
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
    const blob = await descargas[tipo](filtrosAplicados.value ?? filtrosApi.value)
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
  filtrosListos.value = true
  void cargarCatalogos()
  void cargarReportes()
})

watch(
  filtros,
  () => {
    if (!filtrosListos.value) return
    window.clearTimeout(temporizadorFiltros)
    temporizadorFiltros = window.setTimeout(() => {
      void cargarReportes()
    }, 350)
  },
  { deep: true },
)
</script>

<template>
  <section class="mx-auto max-w-7xl" aria-labelledby="titulo-reportes">
    <header class="mb-6">
      <p class="m-0 text-sm font-semibold uppercase tracking-wide text-blue-800">
        Servicio de Alimentación
      </p>
      <h1 id="titulo-reportes" class="mb-1 mt-2 text-3xl font-bold text-slate-900">
        Reportes y estadísticas
      </h1>
      <p class="m-0 text-slate-600">
        Consultá el circuito completo de comidas con totales calculados por el servidor.
      </p>
    </header>

    <ApiErrorNotice
      :error="errorCatalogos"
      :accion-reintentar="cargarCatalogos"
      siempre-reintentar
    />
    <ApiErrorNotice :error="errorDescarga" />

    <ReportFilters
      :model-value="filtros"
      :sectores="sectores"
      :tipos-comida="comidas"
      :tipos-menu="menus"
      :cargando="cargando"
      @update:model-value="actualizarFiltros"
      @submit="cargarReportes"
    />

    <ApiErrorNotice
      class="mt-4"
      :error="errorCarga"
      :accion-reintentar="cargarReportes"
      siempre-reintentar
    />

    <LoadingState v-if="cargando" />

    <template v-if="reportes">
      <KpiCards :indicadores="kpis" />

      <section
        class="mt-5 grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-2"
        aria-label="Gráficos de reportes"
      >
        <ChartTableCard
          titulo="Comparativo del circuito"
          tipo-grafico="bar"
          :chart-data="circuitoChart"
          :chart-options="opcionesBarras"
          :rows="[
            {
              label: 'Circuito',
              pedidas: totales.pedidas,
              autorizadas: totales.autorizadas,
              entregadas: totales.entregadas,
            },
          ]"
          :columns="[
            { key: 'label', label: 'Indicador' },
            { key: 'pedidas', label: 'Pedidas', align: 'right' },
            { key: 'autorizadas', label: 'Autorizadas', align: 'right' },
            { key: 'entregadas', label: 'Entregadas', align: 'right' },
          ]"
          chart-height-class="h-44 md:h-48"
          table-min-width-class="min-w-[28rem]"
        />

        <ChartTableCard
          titulo="Distribución por sector"
          tipo-grafico="doughnut"
          :chart-data="sectoresChartData"
          :chart-options="opcionesDona"
          :rows="sectoresRows"
          :columns="[
            { key: 'label', label: 'Sector' },
            { key: 'pedidas', label: 'Pedidas', align: 'right' },
            { key: 'autorizadas', label: 'Autorizadas', align: 'right' },
            { key: 'entregadas', label: 'Entregadas', align: 'right' },
          ]"
          empty-message="No hay datos por sector para los filtros seleccionados."
        />

        <ChartTableCard
          titulo="Distribución por tipo de menú"
          tipo-grafico="doughnut"
          :chart-data="menusChartData"
          :chart-options="opcionesDona"
          :rows="menusRows"
          :columns="[
            { key: 'label', label: 'Menú' },
            { key: 'pedidas', label: 'Pedidas', align: 'right' },
            { key: 'autorizadas', label: 'Autorizadas', align: 'right' },
            { key: 'entregadas', label: 'Entregadas', align: 'right' },
          ]"
          empty-message="No hay datos por tipo de menú para los filtros seleccionados."
        />

        <ChartTableCard
          titulo="Distribución por tipo de comida"
          tipo-grafico="doughnut"
          :chart-data="comidasChartData"
          :chart-options="opcionesDona"
          :rows="comidasRows"
          :columns="[
            { key: 'label', label: 'Tipo de comida' },
            { key: 'pedidas', label: 'Pedidas', align: 'right' },
            { key: 'autorizadas', label: 'Autorizadas', align: 'right' },
            { key: 'entregadas', label: 'Entregadas', align: 'right' },
          ]"
          empty-message="No hay datos por tipo de comida para los filtros seleccionados."
        />

        <ChartTableCard
          :titulo="`Evolución por ${filtros.periodo === 'dia' ? 'día' : filtros.periodo === 'semana' ? 'semana' : 'mes'}`"
          tipo-grafico="line"
          :chart-data="temporalChartData"
          :chart-options="opcionesLinea"
          :rows="temporalRows"
          :columns="[
            {
              key: 'label',
              label:
                filtros.periodo === 'dia' ? 'Día' : filtros.periodo === 'semana' ? 'Semana' : 'Mes',
            },
            { key: 'pedidas', label: 'Pedidas', align: 'right' },
            { key: 'autorizadas', label: 'Autorizadas', align: 'right' },
            { key: 'entregadas', label: 'Entregadas', align: 'right' },
          ]"
          empty-message="No hay datos temporales para los filtros seleccionados."
          chart-height-class="h-44 md:h-48"
        />
      </section>

      <ExportPanel :exportando="exportando" @exportar="exportar" />
    </template>
  </section>
</template>
