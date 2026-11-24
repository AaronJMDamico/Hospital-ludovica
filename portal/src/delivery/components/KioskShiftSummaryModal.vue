<script setup>
/**
 * Modal de consulta discreta del turno para el Sector Comedor (Issue I18).
 *
 * Permite consultar sin salir del Modo Kiosco:
 * 1. Totales autorizados vs. entregados del día agrupados por comida y menú (``GET /api/deliveries/summary``).
 * 2. Listado cronológico de entregas registradas en el día (``GET /api/deliveries``).
 */
import { ref } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import BaseButton from '@/components/buttons/BaseButton.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import BaseModal from '@/components/modal/BaseModal.vue'
import { formatearHoraIso } from '@/services/delivery'

defineProps({
  abierto: {
    type: Boolean,
    default: false,
  },
  fechaVisual: {
    type: String,
    default: '',
  },
  comidas: {
    type: Array,
    default: () => [],
  },
  turnoFiltroId: {
    type: Number,
    default: null,
  },
  cargando: {
    type: Boolean,
    default: false,
  },
  error: {
    type: Object,
    default: null,
  },
  resumenDia: {
    type: Object,
    default: () => ({
      totales: { autorizadas: 0, entregadas: 0, diferencia: 0 },
      resultados: [],
    }),
  },
  entregasTurno: {
    type: Array,
    default: () => [],
  },
  totalEntregasTurno: {
    type: Number,
    default: 0,
  },
})

const emit = defineEmits(['cerrar', 'actualizar', 'cambiar-turno'])

// Pestañas: 'totales' | 'entregas'
const pestanaActiva = ref('totales')

/** Formatea el nombre del responsable de una entrega (registrado o tercero). */
function formatearResponsable(responsable) {
  if (!responsable) return 'Sin datos'
  const apellido = responsable.apellido ?? ''
  const nombre = responsable.nombre ?? ''
  const dni = responsable.dni ? ` (DNI ${responsable.dni})` : ''
  return `${apellido}, ${nombre}${dni}`.replace(/^,\s*/, '')
}
</script>

<template>
  <BaseModal
    :open="abierto"
    :badge="`Consulta del día · ${fechaVisual}`"
    title="Resumen de entregas y totales del turno"
    max-width="4xl"
    @close="emit('cerrar')"
  >
    <template #header-actions>
      <BaseButton
        variant="secondary"
        :loading="cargando"
        loading-text="Actualizando…"
        @click="emit('actualizar')"
      >
        Actualizar
      </BaseButton>
    </template>

    <!-- Pestañas -->
    <div class="mt-4 grid grid-cols-2 gap-2" role="tablist">
      <button
        type="button"
        role="tab"
        class="min-h-11 cursor-pointer rounded-lg border px-4 py-2 text-sm font-bold transition-colors"
        :class="
          pestanaActiva === 'totales'
            ? 'border-blue-600 bg-blue-600 text-white'
            : 'border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100'
        "
        :aria-selected="pestanaActiva === 'totales'"
        @click="pestanaActiva = 'totales'"
      >
        Totales por comida y menú
      </button>
      <button
        type="button"
        role="tab"
        class="min-h-11 cursor-pointer rounded-lg border px-4 py-2 text-sm font-bold transition-colors"
        :class="
          pestanaActiva === 'entregas'
            ? 'border-blue-600 bg-blue-600 text-white'
            : 'border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100'
        "
        :aria-selected="pestanaActiva === 'entregas'"
        @click="pestanaActiva = 'entregas'"
      >
        Entregas registradas ({{ totalEntregasTurno }})
      </button>
    </div>

    <!-- Contenido -->
    <div class="mt-4">
      <div v-if="cargando" class="grid min-h-48 place-items-center">
        <LoadingSpinner etiqueta="Consultando entregas y totales del día…" />
      </div>

      <ApiErrorNotice
        v-else-if="error"
        :error="error"
        :accion-reintentar="() => emit('actualizar')"
        siempre-reintentar
      />

      <!-- Pestaña 1: Totales autorizados vs entregados por comida/menú -->
      <div v-else-if="pestanaActiva === 'totales'" class="space-y-4">
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div class="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <p class="text-sm font-bold tracking-wider text-slate-500 uppercase">
              Total autorizadas hoy
            </p>
            <p class="mt-1 text-2xl font-black text-slate-900">
              {{ resumenDia?.totales?.autorizadas ?? 0 }}
            </p>
          </div>
          <div class="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
            <p class="text-sm font-bold tracking-wider text-emerald-700 uppercase">
              Total entregadas hoy
            </p>
            <p class="mt-1 text-2xl font-black text-emerald-800">
              {{ resumenDia?.totales?.entregadas ?? 0 }}
            </p>
          </div>
          <div class="rounded-xl border border-blue-200 bg-blue-50 p-4">
            <p class="text-sm font-bold tracking-wider text-blue-700 uppercase">
              Pendientes de retirar
            </p>
            <p class="mt-1 text-2xl font-black text-blue-800">
              {{ resumenDia?.totales?.diferencia ?? 0 }}
            </p>
          </div>
        </div>

        <EmptyState
          v-if="!resumenDia?.resultados?.length"
          titulo="Sin comidas autorizadas para la fecha de hoy"
          descripcion="Todavía no se registran autorizaciones ni entregas para el día actual."
        />

        <div v-else class="overflow-x-auto rounded-xl border border-slate-200">
          <table class="w-full border-collapse text-left text-sm">
            <thead class="border-b border-slate-200 bg-slate-50 text-sm font-bold text-slate-600 uppercase">
              <tr>
                <th class="px-4 py-3">Comida</th>
                <th class="px-4 py-3">Tipo de menú</th>
                <th class="px-4 py-3 text-right">Autorizadas</th>
                <th class="px-4 py-3 text-right">Entregadas</th>
                <th class="px-4 py-3 text-right">Pendientes</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-200">
              <tr
                v-for="(fila, idx) in resumenDia.resultados"
                :key="idx"
                class="hover:bg-slate-50"
              >
                <td class="px-4 py-3 font-bold text-slate-900">
                  {{ fila.grupo?.comida?.nombre ?? fila.grupo?.comida_nombre ?? '—' }}
                </td>
                <td class="px-4 py-3 text-slate-700 capitalize">
                  {{ fila.grupo?.tipo_menu?.nombre ?? fila.grupo?.tipo_menu_nombre ?? '—' }}
                </td>
                <td class="px-4 py-3 text-right font-semibold text-slate-900">
                  {{ fila.autorizadas ?? 0 }}
                </td>
                <td class="px-4 py-3 text-right font-bold text-emerald-700">
                  {{ fila.entregadas ?? 0 }}
                </td>
                <td class="px-4 py-3 text-right font-bold text-blue-700">
                  {{ fila.diferencia ?? 0 }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Pestaña 2: Historial de entregas del turno / día -->
      <div v-else class="space-y-3">
        <div
          v-if="comidas.length"
          class="flex flex-wrap items-center gap-2"
          role="group"
          aria-label="Filtrar entregas por turno de comida"
        >
          <button
            type="button"
            class="min-h-12 cursor-pointer rounded-xl border px-3.5 py-2 text-sm font-extrabold transition-colors"
            :class="
              turnoFiltroId === null
                ? 'border-blue-700 bg-blue-700 text-white'
                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
            "
            @click="emit('cambiar-turno', null)"
          >
            Todos los turnos
          </button>
          <button
            v-for="turno in comidas"
            :key="turno.id"
            type="button"
            class="min-h-12 cursor-pointer rounded-xl border px-3.5 py-2 text-sm font-extrabold transition-colors"
            :class="
              turnoFiltroId === turno.id
                ? 'border-blue-700 bg-blue-700 text-white'
                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
            "
            @click="emit('cambiar-turno', turno.id)"
          >
            {{ turno.nombre }}
          </button>
        </div>
        <EmptyState
          v-if="entregasTurno.length === 0"
          titulo="Aún no se registraron entregas hoy"
          descripcion="Las entregas confirmadas durante el turno aparecerán listadas acá."
        />

        <article
          v-for="entrega in entregasTurno"
          :key="entrega.id"
          class="rounded-xl border border-slate-200 bg-slate-50 p-4"
        >
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2.5">
            <div class="flex items-center gap-2">
              <span class="rounded-md bg-blue-100 px-2 py-0.5 text-sm font-extrabold text-blue-800">
                #{{ entrega.id }}
              </span>
              <span class="text-sm font-bold text-slate-900">
                {{ formatearHoraIso(entrega.fecha_hora) }} hs
              </span>
              <span class="text-sm text-slate-600">
                · Responsable: <strong>{{ formatearResponsable(entrega.responsable) }}</strong>
              </span>
            </div>
            <span class="rounded-full bg-emerald-100 px-2.5 py-0.5 text-sm font-bold text-emerald-800">
              {{ entrega.total ?? entrega.items?.length ?? 0 }}
              {{ (entrega.total ?? entrega.items?.length ?? 0) === 1 ? 'vianda' : 'viandas' }}
            </span>
          </div>

          <ul class="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
            <li
              v-for="item in entrega.items"
              :key="item.autorizacion_detalle_id"
              class="flex items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
            >
              <div>
                <p class="font-bold text-slate-900">
                  {{ item.persona?.apellido }}, {{ item.persona?.nombre }}
                </p>
                <p class="text-slate-500">DNI {{ item.persona?.dni }}</p>
              </div>
              <span class="rounded-full bg-slate-100 px-2 py-0.5 font-semibold text-slate-700 capitalize">
                {{ item.tipo_comida?.nombre }} · {{ item.tipo_menu?.nombre }}
              </span>
            </li>
          </ul>
        </article>
      </div>
    </div>

    <template #footer>
      <BaseButton variant="secondary" @click="emit('cerrar')">
        Cerrar
      </BaseButton>
    </template>
  </BaseModal>
</template>
