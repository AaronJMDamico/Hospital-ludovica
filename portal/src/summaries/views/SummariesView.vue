<script setup>
/** Muestra totales por sector, fecha, comida y menú, con sus exportaciones CSV. */
import { computed, onMounted, reactive, ref } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import { descargarBlob } from '@/services/download'
import {
  descargarComidasAutorizadas,
  descargarResumenAutorizaciones,
  obtenerResumenAutorizaciones,
} from '@/services/summaries'
import { http } from '@/services/httpClient'

const filtros = reactive({
  fechaInicio: '',
  fechaFin: '',
  sector: '',
  comida: '',
  menu: '',
  condicion: 'todas',
})
const sectores = ref([])
const menus = ref([])
const tiposComida = ref([])
const resumen = ref(null)
const filtrosConsultados = ref('')
const cargando = ref(false)
const descargandoDetalle = ref(false)
const descargandoTotales = ref(false)
const errorCarga = ref(null)
const errorCatalogos = ref(null)
const errorDescarga = ref(null)

/** Construye el conjunto común de filtros para consultas y exportaciones. */
const filtrosApi = computed(() => ({
  fecha_inicio: filtros.fechaInicio,
  fecha_fin: filtros.fechaFin,
  sector_id: filtros.sector,
  tipo_comida_id: filtros.comida,
  tipo_menu_id: filtros.menu,
  condicion: filtros.condicion,
  agrupar: ['dia', 'sector', 'comida', 'tipo_menu'],
}))
const filtrosCoinciden = computed(
  () => filtrosConsultados.value === JSON.stringify(filtrosApi.value),
)

/** Combina el desglose regular, excepción y residentes para mostrar todas las filas. */
const filas = computed(() => {
  const desglose = resumen.value?.totales_por_condicion
  if (!desglose) {
    return (resumen.value?.resultados ?? []).map((fila) => ({
      ...fila,
      condicion: filtros.condicion === 'todas' ? (fila.grupo?.condicion ?? '') : filtros.condicion,
    }))
  }
  return ['regular', 'excepcion', 'residentes'].flatMap((condicion) =>
    (desglose[condicion]?.resultados ?? []).map((fila) => ({ ...fila, condicion })),
  )
})

/** Suma las métricas del desglose, incluidos los almuerzos de residentes. */
const totales = computed(() => {
  const categorias = resumen.value?.totales_por_condicion
  if (!categorias) return resumen.value?.totales ?? null
  return ['regular', 'excepcion', 'residentes'].reduce(
    (suma, condicion) => {
      const totalesCategoria = categorias[condicion]?.totales ?? {}
      for (const clave of ['pedidas', 'autorizadas', 'diferencia']) {
        suma[clave] += totalesCategoria[clave] ?? 0
      }
      return suma
    },
    { pedidas: 0, autorizadas: 0, diferencia: 0 },
  )
})

/** Carga catálogos para los filtros sin mezclar fallos con la consulta del resumen. */
async function cargarCatalogos() {
  errorCatalogos.value = null
  try {
    const [respuestaSectores, respuestaMenus, respuestaComidas] = await Promise.all([
      http.get('sectors'),
      http.get('menu-types'),
      http.get('food-types'),
    ])
    sectores.value = respuestaSectores.items ?? []
    menus.value = respuestaMenus.items ?? []
    tiposComida.value = respuestaComidas.items ?? []
  } catch (error) {
    errorCatalogos.value = error
  }
}

/** Consulta totales con los filtros actualmente seleccionados. */
async function cargarResumen() {
  errorCarga.value = null
  resumen.value = null
  if (!filtros.fechaInicio || !filtros.fechaFin) {
    errorCarga.value = { mensaje: 'Indicá una fecha de inicio y una fecha de fin.' }
    return
  }
  if (filtros.fechaFin < filtros.fechaInicio) {
    errorCarga.value = {
      mensaje: 'Ingrese un rango de fechas válido',
      validacionLocal: true,
    }
    return
  }
  cargando.value = true
  try {
    const parametros = filtrosApi.value
    const respuesta = await obtenerResumenAutorizaciones(parametros)
    resumen.value = respuesta
    filtrosConsultados.value = JSON.stringify(parametros)
  } catch (error) {
    errorCarga.value = error
  } finally {
    cargando.value = false
  }
}

/** Exporta el listado nominal con exactamente los filtros del formulario. */
async function exportarDetalle() {
  descargandoDetalle.value = true
  errorDescarga.value = null
  try {
    const filtrosNominales = { ...filtrosApi.value }
    delete filtrosNominales.agrupar
    const blob = await descargarComidasAutorizadas(filtrosNominales)
    descargarBlob(blob, 'comidas_autorizadas.csv')
  } catch (error) {
    errorDescarga.value = error
  } finally {
    descargandoDetalle.value = false
  }
}

/** Exporta los totales por grupo con exactamente los filtros del formulario. */
async function exportarTotales() {
  descargandoTotales.value = true
  errorDescarga.value = null
  try {
    const blob = await descargarResumenAutorizaciones(filtrosApi.value)
    descargarBlob(blob, 'resumen_autorizaciones.csv')
  } catch (error) {
    errorDescarga.value = error
  } finally {
    descargandoTotales.value = false
  }
}

/** Presenta identificadores de grupo en un formato legible para la tabla. */
function nombreGrupo(valor) {
  if (valor && typeof valor === 'object') return valor.nombre
  return valor ?? '—'
}

/** Presenta una fecha ISO sin convertirla a otra zona horaria. */
function formatearFecha(fecha) {
  if (!fecha) return '—'
  const [anio, mes, dia] = fecha.split('-')
  return `${dia}/${mes}/${anio}`
}

/** Formatea una fecha local sin desplazar el día por zona horaria. */
function fechaPredeterminada(diasAtras = 0) {
  const fecha = new Date()
  fecha.setDate(fecha.getDate() - diasAtras)
  return [
    fecha.getFullYear(),
    String(fecha.getMonth() + 1).padStart(2, '0'),
    String(fecha.getDate()).padStart(2, '0'),
  ].join('-')
}

onMounted(() => {
  filtros.fechaInicio = fechaPredeterminada(6)
  filtros.fechaFin = fechaPredeterminada()
  void cargarCatalogos()
  void cargarResumen()
})
</script>

<template>
  <section class="mx-auto max-w-7xl" aria-labelledby="titulo-resumenes">
    <header class="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <p class="m-0 text-sm font-semibold uppercase tracking-wide text-blue-800">
          Servicio de Alimentación
        </p>
        <h1 id="titulo-resumenes" class="mb-1 mt-2 text-3xl font-bold text-slate-900">
          Resúmenes y exportaciones
        </h1>
        <p class="m-0 text-slate-600">
          Consultá comidas pedidas y autorizadas por sector, fecha, comida y menú.
        </p>
      </div>
    </header>

    <ApiErrorNotice
      :error="errorCatalogos"
      :accion-reintentar="cargarCatalogos"
      siempre-reintentar
    />
    <ApiErrorNotice :error="errorDescarga" />

    <form
      class="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
      @submit.prevent="cargarResumen"
    >
      <div>
        <label for="resumen-desde" class="mb-1.5 block text-sm font-medium text-slate-900"
          >Desde</label
        >
        <input
          id="resumen-desde"
          v-model="filtros.fechaInicio"
          class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"
          type="date"
          required
        />
      </div>
      <div>
        <label for="resumen-hasta" class="mb-1.5 block text-sm font-medium text-slate-900"
          >Hasta</label
        >
        <input
          id="resumen-hasta"
          v-model="filtros.fechaFin"
          class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"
          type="date"
          required
        />
      </div>
      <div>
        <label for="resumen-sector" class="mb-1.5 block text-sm font-medium text-slate-900"
          >Sector</label
        >
        <select
          id="resumen-sector"
          v-model="filtros.sector"
          class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"
        >
          <option value="">Todos los sectores</option>
          <option v-for="sector in sectores" :key="sector.id" :value="String(sector.id)">
            {{ sector.nombre }}
          </option>
        </select>
      </div>
      <div>
        <label for="resumen-comida" class="mb-1.5 block text-sm font-medium text-slate-900"
          >Comida</label
        >
        <select
          id="resumen-comida"
          v-model="filtros.comida"
          class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"
        >
          <option value="">Todas las comidas</option>
          <option v-for="comida in tiposComida" :key="comida.id" :value="String(comida.id)">
            {{ comida.nombre }}
          </option>
        </select>
      </div>
      <div>
        <label for="resumen-menu" class="mb-1.5 block text-sm font-medium text-slate-900"
          >Tipo de menú</label
        >
        <select
          id="resumen-menu"
          v-model="filtros.menu"
          class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"
        >
          <option value="">Todos los menús</option>
          <option v-for="menu in menus" :key="menu.id" :value="String(menu.id)">
            {{ menu.nombre }}
          </option>
        </select>
      </div>
      <div>
        <label for="resumen-condicion" class="mb-1.5 block text-sm font-medium text-slate-900"
          >Condición</label
        >
        <select
          id="resumen-condicion"
          v-model="filtros.condicion"
          class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"
        >
          <option value="todas">Todas</option>
          <option value="regular">Regular</option>
          <option value="excepcion">Excepción</option>
        </select>
      </div>
      <div class="flex items-end">
        <button
          class="min-h-11 w-full cursor-pointer rounded-md bg-blue-700 px-4 py-2 font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
          type="submit"
          :disabled="cargando"
        >
          {{ cargando ? 'Consultando…' : 'Aplicar filtros' }}
        </button>
      </div>
    </form>

    <div class="mt-4">
      <ApiErrorNotice
        :error="errorCarga"
        :accion-reintentar="errorCarga?.validacionLocal ? null : cargarResumen"
        siempre-reintentar
      />
    </div>

    <template v-if="resumen">
      <section class="mt-5 grid gap-3 sm:grid-cols-3" aria-label="Totales del período">
        <article class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p class="m-0 text-sm text-slate-500">Pedidas</p>
          <p class="mb-0 mt-1 text-2xl font-bold text-slate-900">{{ totales?.pedidas ?? 0 }}</p>
        </article>
        <article class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p class="m-0 text-sm text-slate-500">Autorizadas</p>
          <p class="mb-0 mt-1 text-2xl font-bold text-emerald-700">
            {{ totales?.autorizadas ?? 0 }}
          </p>
        </article>
        <article class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p class="m-0 text-sm text-slate-500">Diferencia</p>
          <p class="mb-0 mt-1 text-2xl font-bold text-amber-700">{{ totales?.diferencia ?? 0 }}</p>
        </article>
      </section>

      <div class="mt-5 flex flex-wrap justify-end gap-3">
        <button
          class="min-h-11 cursor-pointer rounded-lg border border-blue-700 px-4 py-2.5 text-sm font-semibold text-blue-800 hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-60"
          type="button"
          :disabled="descargandoDetalle || cargando || !filtrosCoinciden"
          @click="exportarDetalle"
        >
          {{ descargandoDetalle ? 'Preparando CSV…' : 'Descargar detalle nominal CSV' }}
        </button>
        <button
          class="min-h-11 cursor-pointer rounded-lg bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
          type="button"
          :disabled="descargandoTotales || cargando || !filtrosCoinciden"
          @click="exportarTotales"
        >
          {{ descargandoTotales ? 'Preparando CSV…' : 'Descargar totales CSV' }}
        </button>
      </div>

      <div class="mt-4 overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table class="w-full min-w-272 text-left text-sm text-slate-700">
          <thead class="bg-slate-50 text-sm uppercase tracking-wide text-slate-600">
            <tr>
              <th class="px-4 py-3">Fecha</th>
              <th class="px-4 py-3">Sector</th>
              <th class="px-4 py-3">Comida</th>
              <th class="px-4 py-3">Menú</th>
              <th class="px-4 py-3">Grupo</th>
              <th class="px-4 py-3 text-right">Pedidas</th>
              <th class="px-4 py-3 text-right">Autorizadas</th>
              <th class="px-4 py-3 text-right">Diferencia</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="(fila, indice) in filas" :key="`${indice}-${fila.condicion}`">
              <td class="px-4 py-3">{{ formatearFecha(fila.grupo.dia) }}</td>
              <td class="px-4 py-3">{{ nombreGrupo(fila.grupo.sector) }}</td>
              <td class="px-4 py-3">{{ nombreGrupo(fila.grupo.comida) }}</td>
              <td class="px-4 py-3">{{ nombreGrupo(fila.grupo.tipo_menu) }}</td>
              <td class="px-4 py-3 capitalize">{{ fila.condicion }}</td>
              <td class="px-4 py-3 text-right tabular-nums">{{ fila.pedidas }}</td>
              <td class="px-4 py-3 text-right tabular-nums">{{ fila.autorizadas }}</td>
              <td class="px-4 py-3 text-right tabular-nums">{{ fila.diferencia }}</td>
            </tr>
            <tr v-if="filas.length === 0">
              <td class="px-4 py-8 text-center text-slate-500" colspan="8">
                No hay resultados para los filtros elegidos.
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>
