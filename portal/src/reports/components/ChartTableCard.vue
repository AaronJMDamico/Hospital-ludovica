<script setup>
/** Tarjeta reutilizable con gráfico Chart.js y tabla detallada responsive. */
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

const props = defineProps({
  titulo: { type: String, required: true },
  tipoGrafico: { type: String, default: 'doughnut' },
  chartData: { type: Object, required: true },
  chartOptions: { type: Object, required: true },
  rows: { type: Array, default: () => [] },
  columns: { type: Array, default: () => [] },
  emptyMessage: { type: String, default: 'No hay datos para los filtros seleccionados.' },
  chartHeightClass: { type: String, default: 'h-48 md:h-56' },
  tableMinWidthClass: { type: String, default: 'min-w-[24rem]' },
})

/** Selecciona el componente Chart.js correspondiente al tipo solicitado.
 *
 * @returns {object} Componente gráfico compatible con vue-chartjs.
 */
const grafico = () => ({
  bar: Bar,
  doughnut: Doughnut,
  line: Line,
}[props.tipoGrafico] ?? Doughnut)
</script>

<template>
  <article
    class="min-w-0 rounded-xl border border-slate-200 bg-white p-3 shadow-sm md:p-5"
    role="region"
    :aria-label="titulo"
  >
    <h2 class="m-0 text-lg font-bold text-slate-900">{{ titulo }}</h2>

    <div
      v-if="rows.length"
      class="mt-4 min-w-0 max-w-full overflow-hidden"
      :class="chartHeightClass"
      role="img"
      :aria-label="`Gráfico de ${titulo}`"
    >
      <component :is="grafico()" :data="chartData" :options="chartOptions" />
    </div>
    <p
      v-else
      class="mt-4 rounded-lg bg-slate-50 px-4 py-6 text-center text-sm text-slate-500"
      role="status"
    >
      {{ emptyMessage }}
    </p>

    <slot name="table"></slot>

    <div v-if="rows.length && columns.length" class="mt-4 overflow-x-auto">
      <table :class="[tableMinWidthClass, 'w-full text-sm']">
        <thead v-if="columns.length">
          <tr class="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
            <th v-for="column in columns" :key="column.key" class="py-2" :class="{ 'text-right': column.align === 'right' }">
              {{ column.label }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, indice) in rows" :key="`${row.label}-${indice}`" class="border-t border-slate-100">
            <th class="py-2 text-left font-medium">{{ row.label }}</th>
            <td
              v-for="column in columns.slice(1)"
              :key="column.key"
              class="py-2"
              :class="column.align === 'right' ? 'text-right' : 'text-left'"
            >
              {{ row[column.key] }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </article>
</template>
