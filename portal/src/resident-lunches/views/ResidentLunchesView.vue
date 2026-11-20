<script setup>
/** Permite generar almuerzos autorizados para residentes activos. */
import { computed, onMounted, ref } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import ConfirmModal from '@/components/modal/ConfirmModal.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import { generarAlmuerzosResidentes, listarResidentesActivos } from '@/services/residentLunches'

const residentes = ref([])
const seleccionados = ref([])
const busqueda = ref('')
const fechaInicio = ref(fechaLocalActual())
const fechaFin = ref('')
const cargandoResidentes = ref(false)
const generando = ref(false)
const confirmacionAbierta = ref(false)
const errorCarga = ref(null)
const errorGeneracion = ref(null)
const aviso = ref('')
const resultado = ref(null)

const residentesFiltrados = computed(() => {
  const texto = busqueda.value.trim().toLocaleLowerCase('es-AR')
  if (!texto) return residentes.value
  return residentes.value.filter((persona) =>
    `${persona.apellido} ${persona.nombre} ${persona.dni}`
      .toLocaleLowerCase('es-AR')
      .includes(texto),
  )
})
const fechasValidas = computed(() => {
  if (!fechaInicio.value || fechaInicio.value < fechaLocalActual()) return false
  if (fechaFin.value && fechaFin.value < fechaInicio.value) return false
  if (!fechaFin.value) return true
  const dias = (Date.parse(`${fechaFin.value}T00:00:00Z`) - Date.parse(`${fechaInicio.value}T00:00:00Z`)) / 86_400_000 + 1
  return dias <= 31
})
const fechasSeleccionadas = computed(() => {
  if (!fechaFin.value || fechaFin.value === fechaInicio.value) return formatearFecha(fechaInicio.value)
  return `${formatearFecha(fechaInicio.value)} a ${formatearFecha(fechaFin.value)}`
})

/** Devuelve la fecha local actual en formato AAAA-MM-DD. */
function fechaLocalActual() {
  const ahora = new Date()
  const local = new Date(ahora.getTime() - ahora.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 10)
}

/** Presenta una fecha ISO como dd/mm/aaaa sin alterar el valor de origen. */
function formatearFecha(fecha) {
  if (!fecha) return '—'
  const [anio, mes, dia] = fecha.split('-')
  return `${dia}/${mes}/${anio}`
}

/** Carga residentes activos para permitir exclusiones por nombre. */
async function cargarResidentes() {
  cargandoResidentes.value = true
  errorCarga.value = null
  try {
    residentes.value = await listarResidentesActivos()
    seleccionados.value = seleccionados.value.filter((id) =>
      residentes.value.some((persona) => persona.id === id),
    )
  } catch (error) {
    errorCarga.value = error
  } finally {
    cargandoResidentes.value = false
  }
}

/** Alterna la exclusión puntual de un residente. */
function alternarResidente(personaId) {
  seleccionados.value = seleccionados.value.includes(personaId)
    ? seleccionados.value.filter((id) => id !== personaId)
    : [...seleccionados.value, personaId]
}

/** Selecciona o desmarca los residentes visibles según el filtro actual. */
function alternarVisibles(evento) {
  const idsVisibles = residentesFiltrados.value.map((persona) => persona.id)
  if (evento.target.checked) {
    seleccionados.value = [...new Set([...seleccionados.value, ...idsVisibles])]
  } else {
    seleccionados.value = seleccionados.value.filter((id) => !idsVisibles.includes(id))
  }
}

/** Busca el nombre de una persona a partir de su identificador. */
function nombreResidente(personaId) {
  const persona = residentes.value.find((item) => item.id === personaId)
  return persona ? `${persona.apellido}, ${persona.nombre}` : `Residente ID ${personaId}`
}

/** Abre la confirmación para evitar generar pedidos por un clic accidental. */
function solicitarGeneracion() {
  errorGeneracion.value = null
  aviso.value = ''
  resultado.value = null
  if (!fechasValidas.value) {
    errorGeneracion.value = {
      mensaje: fechaInicio.value < fechaLocalActual()
        ? 'La fecha inicial no puede ser anterior a hoy.'
        : fechaFin.value && fechaFin.value < fechaInicio.value
          ? 'La fecha final no puede ser anterior a la inicial.'
          : 'El rango admite hasta 31 días.',
    }
    return
  }
  confirmacionAbierta.value = true
}

/** Envía una sola solicitud de generación después de la confirmación explícita. */
async function confirmarGeneracion() {
  generando.value = true
  errorGeneracion.value = null
  aviso.value = ''
  const datos = {
    fecha_inicio: fechaInicio.value,
    excluir_person_ids: [...seleccionados.value],
  }
  if (fechaFin.value) datos.fecha_fin = fechaFin.value

  try {
    resultado.value = await generarAlmuerzosResidentes(datos)
    aviso.value = resultado.value.generados
      ? `Se generaron ${resultado.value.generados} almuerzos autorizados.`
      : 'No se generaron almuerzos; revisá los motivos de omisión.'
    confirmacionAbierta.value = false
  } catch (error) {
    errorGeneracion.value = error
    confirmacionAbierta.value = false
  } finally {
    generando.value = false
  }
}

onMounted(cargarResidentes)
</script>

<template>
  <section class="mx-auto grid max-w-7xl gap-6" aria-labelledby="titulo-almuerzos-residentes">
    <header>
      <p class="m-0 text-sm font-semibold uppercase tracking-wide text-blue-800">Servicio de Alimentación</p>
      <h1 id="titulo-almuerzos-residentes" class="mb-1 mt-2 text-3xl font-bold text-slate-900">Almuerzos de residentes</h1>
      <p class="m-0 max-w-4xl text-slate-600">
        Generá almuerzos ya autorizados para residentes activos. No consumen cupos. Las personas
        excluidas o que ya tengan un almuerzo asignado para una fecha se informarán en el resultado.
      </p>
    </header>

    <BaseAlert v-if="aviso" tipo="confirmacion" titulo="Operación finalizada">{{ aviso }}</BaseAlert>
    <ApiErrorNotice :error="errorCarga" :accion-reintentar="cargarResidentes" siempre-reintentar />
    <ApiErrorNotice :error="errorGeneracion" />

    <section class="grid gap-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm" aria-labelledby="titulo-periodo">
      <div>
        <h2 id="titulo-periodo" class="m-0 text-xl font-bold text-slate-900">Período y exclusiones</h2>
        <p class="mb-0 mt-1 text-sm text-slate-600">Elegí una fecha o un rango de hasta 31 días.</p>
      </div>

      <div class="grid gap-4 sm:grid-cols-2">
        <label class="grid gap-1.5 text-sm font-medium text-slate-900">
          Fecha inicial
          <input v-model="fechaInicio" class="min-h-11 rounded-lg border border-slate-300 bg-slate-50 px-3" type="date" :min="fechaLocalActual()" required>
        </label>
        <label class="grid gap-1.5 text-sm font-medium text-slate-900">
          Fecha final <span class="font-normal text-slate-600">(opcional)</span>
          <input v-model="fechaFin" class="min-h-11 rounded-lg border border-slate-300 bg-slate-50 px-3" type="date" :min="fechaInicio">
        </label>
      </div>
      <p v-if="fechaInicio && fechaInicio < fechaLocalActual()" class="m-0 text-sm font-medium text-red-700" role="alert">
        No se pueden generar almuerzos para una fecha anterior a la actual
      </p>

      <div class="grid gap-3">
        <div class="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 class="m-0 text-lg font-bold text-slate-900">Excluir residentes</h2>
            <p class="mb-0 mt-1 text-sm text-slate-600">La selección se aplica a todas las fechas del rango.</p>
          </div>
          <div class="flex flex-wrap items-end gap-3">
            <label class="grid gap-1 text-sm font-medium text-slate-800">
              Buscar por nombre, apellido o DNI
              <input v-model="busqueda" class="min-h-11 rounded-lg border border-slate-300 bg-slate-50 px-3" type="search" autocomplete="off">
            </label>
            <button class="min-h-11 cursor-pointer rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60" type="button" :disabled="cargandoResidentes" @click="cargarResidentes">
              {{ cargandoResidentes ? 'Actualizando…' : 'Actualizar lista' }}
            </button>
          </div>
        </div>

        <div v-if="cargandoResidentes" class="py-5 text-center"><LoadingSpinner etiqueta="Cargando residentes activos…" /></div>
        <EmptyState v-else-if="!errorCarga && residentes.length === 0" titulo="No hay residentes activos" descripcion="No hay personas elegibles para generar almuerzos en este momento." />
        <EmptyState v-else-if="!errorCarga && residentesFiltrados.length === 0" titulo="No hay coincidencias" descripcion="Probá con otro nombre, apellido o DNI." />
        <div v-else class="overflow-x-auto rounded-lg border border-slate-200">
          <table class="w-full min-w-xl text-left text-sm text-slate-700">
            <caption class="sr-only">Residentes activos y exclusiones de la generación</caption>
            <thead class="bg-slate-50 text-sm uppercase tracking-wide text-slate-600">
              <tr>
                <th scope="col" class="min-w-28 px-4 py-3">
                  <label for="excluir-todos-residentes" class="inline-flex min-h-11 cursor-pointer items-center gap-2 text-sm font-semibold normal-case">
                    <input id="excluir-todos-residentes" type="checkbox" aria-label="Alternar exclusión de todos los residentes visibles" :checked="residentesFiltrados.length > 0 && residentesFiltrados.every((persona) => seleccionados.includes(persona.id))" @change="alternarVisibles">
                    <span>Todos</span>
                  </label>
                </th>
                <th scope="col" class="px-4 py-3">Apellido y nombre</th>
                <th scope="col" class="px-4 py-3">DNI</th>
                <th scope="col" class="px-4 py-3">Menú</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="persona in residentesFiltrados" :key="persona.id" class="hover:bg-slate-50">
                <td class="px-4 py-3"><input :id="`excluir-residente-${persona.id}`" type="checkbox" :checked="seleccionados.includes(persona.id)" @change="alternarResidente(persona.id)"></td>
                <td class="px-4 py-3"><label class="cursor-pointer font-medium text-slate-900" :for="`excluir-residente-${persona.id}`">{{ persona.apellido }}, {{ persona.nombre }}</label></td>
                <td class="px-4 py-3">{{ persona.dni }}</td>
                <td class="px-4 py-3">{{ persona.tipo_menu?.nombre ?? 'Sin menú' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="m-0 text-sm text-slate-600" aria-live="polite">{{ seleccionados.length }} residentes seleccionados para excluir.</p>
      </div>

      <footer class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4">
        <p class="m-0 text-sm text-slate-600">Al confirmar, la generación queda autorizada y disponible para el comedor.</p>
        <button class="min-h-11 cursor-pointer rounded-lg bg-blue-700 px-4 py-2 font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60" type="button" :disabled="cargandoResidentes || generando || !residentes.length || !fechasValidas" @click="solicitarGeneracion">
          Generar almuerzos
        </button>
      </footer>
    </section>

    <section v-if="resultado" class="grid gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm" aria-labelledby="titulo-resultado" aria-live="polite">
      <div>
        <h2 id="titulo-resultado" class="m-0 text-xl font-bold text-slate-900">Resultado de la generación</h2>
        <p class="mb-0 mt-1 text-sm text-slate-600">Período solicitado: {{ fechasSeleccionadas }}</p>
      </div>
      <dl class="grid gap-3 sm:grid-cols-3">
        <div class="rounded-lg bg-slate-50 p-4"><dt class="text-sm text-slate-600">Almuerzos generados</dt><dd class="mb-0 mt-1 text-2xl font-bold text-emerald-700">{{ resultado.generados }}</dd></div>
        <div class="rounded-lg bg-slate-50 p-4"><dt class="text-sm text-slate-600">Fechas generadas o ampliadas</dt><dd class="mb-0 mt-1 font-semibold text-slate-900">{{ resultado.fechas?.map(formatearFecha).join(', ') || 'Ninguna' }}</dd></div>
        <div class="rounded-lg bg-slate-50 p-4"><dt class="text-sm text-slate-600">Personas omitidas</dt><dd class="mb-0 mt-1 text-2xl font-bold text-slate-900">{{ resultado.omitidos?.length ?? 0 }}</dd></div>
      </dl>
      <div>
        <h3 class="mb-2 mt-2 font-semibold text-slate-900">Detalle de omisiones</h3>
        <EmptyState v-if="!resultado.omitidos?.length" titulo="No hubo personas omitidas" />
        <ul v-else class="grid gap-2">
          <li v-for="(omitido, indice) in resultado.omitidos" :key="`${omitido.person_id}-${omitido.fecha}-${indice}`" class="rounded-lg bg-slate-50 p-3 text-sm text-slate-800">
            <strong>{{ nombreResidente(omitido.person_id) }}</strong> · {{ formatearFecha(omitido.fecha) }} — {{ omitido.motivo }}
          </li>
        </ul>
      </div>
    </section>

    <ConfirmModal
      :abierto="confirmacionAbierta"
      titulo="¿Generar almuerzos autorizados?"
      :mensaje="`Se crearán los almuerzos para ${fechasSeleccionadas}. La operación quedará disponible para el comedor.`"
      texto-confirmar="Confirmar generación"
      :peligroso="false"
      :cargando="generando"
      @confirmar="confirmarGeneracion"
      @cancelar="confirmacionAbierta = false"
    />
  </section>
</template>
