<script setup>
/** Permite buscar Residentes y sumarlos al borrador del pedido. */
import { computed, onUnmounted, ref, watch } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import { useRequestStore } from '@/stores/request'

const requestStore = useRequestStore()
const textoBusqueda = ref('')
const debounceMs = 350
let temporizadorBusqueda = null
const residentesAgregadosIds = computed(() =>
  new Set(requestStore.residentesAgregados.map((persona) => persona.id)),
)

/** Limpia el filtro y sus resultados tras confirmar la carga del pedido. */
function limpiarBusqueda() {
  textoBusqueda.value = ''
}

defineExpose({ limpiarBusqueda })

/** Devuelve el nombre de una persona para sus resultados de búsqueda. */
function nombreCompleto(persona) {
  return `${persona.apellido}, ${persona.nombre}`
}

/** Presenta el menú con inicial mayúscula sin modificar el dato del store. */
function nombreMenu(tipoMenu) {
  const nombre = tipoMenu?.nombre
  if (!nombre) return 'Sin tipo de menú'
  return nombre.charAt(0).toLocaleUpperCase('es-AR') + nombre.slice(1)
}

/** Solicita otra página de los resultados de Residentes. */
function cambiarPaginaResidentes(pagina) {
  return requestStore.buscarResidentes(textoBusqueda.value, pagina)
}

watch(textoBusqueda, (valor) => {
  if (temporizadorBusqueda) clearTimeout(temporizadorBusqueda)
  requestStore.limpiarBusquedaResidentes()
  if (!valor.trim()) return
  temporizadorBusqueda = setTimeout(() => {
    void requestStore.buscarResidentes(valor, 1)
  }, debounceMs)
})

onUnmounted(() => {
  if (temporizadorBusqueda) clearTimeout(temporizadorBusqueda)
  requestStore.limpiarBusquedaResidentes()
})
</script>

<template>
        <section class="grid gap-4" aria-labelledby="titulo-residentes">
          <div>
            <h2 id="titulo-residentes" class="text-xl font-bold text-slate-950">
              Agregar Residentes
            </h2>
            <p id="ayuda-busqueda-residentes" class="mt-1 text-sm text-slate-700">
              Buscá por DNI o por nombre y apellido. Los Residentes se incorporan al borrador, no se
              crean ni modifican.
            </p>
          </div>

          <div class="grid gap-1.5">
            <label for="busqueda-residentes" class="text-sm font-semibold text-slate-900"
              >DNI o nombre y apellido</label
            >
            <div class="relative">
              <svg
                class="pointer-events-none absolute left-3.5 top-1/2 size-5 -translate-y-1/2 text-slate-500"
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.8"
                aria-hidden="true"
              >
                <circle cx="10.8" cy="10.8" r="6.8" />
                <path stroke-linecap="round" d="m16 16 4.2 4.2" />
              </svg>
              <input
                id="busqueda-residentes"
                v-model="textoBusqueda"
                type="search"
                inputmode="search"
                autocomplete="off"
                placeholder="Ej.: 30111222 o Ana Pérez"
                aria-describedby="ayuda-busqueda-residentes error-validacion-residentes"
                :aria-invalid="Boolean(requestStore.errorValidacionBusqueda)"
                :disabled="requestStore.cargandoTiposPersonal"
                class="min-h-12 w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-11 pr-3.5 text-base text-slate-950 placeholder:text-slate-500 transition-colors duration-150 focus-visible:border-blue-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 motion-reduce:transition-none disabled:cursor-not-allowed disabled:bg-slate-100"
              />
            </div>
            <p
              v-if="requestStore.errorValidacionBusqueda"
              id="error-validacion-residentes"
              class="text-sm font-medium text-red-800"
              role="alert"
            >
              {{ requestStore.errorValidacionBusqueda }}
            </p>
            <span v-else id="error-validacion-residentes" class="sr-only"
              >Sin errores de validación.</span
            >
          </div>

          <ApiErrorNotice
            v-if="requestStore.errorTiposPersonal || requestStore.errorBusquedaResidentes"
            :error="requestStore.errorTiposPersonal || requestStore.errorBusquedaResidentes"
            :accion-reintentar="requestStore.cargarDatosIniciales"
            siempre-reintentar
          />
          <div v-if="requestStore.cargandoBusquedaResidentes" class="py-2">
            <LoadingSpinner etiqueta="Buscando Residentes…" />
          </div>
          <div
            v-else-if="requestStore.residentesEncontrados.length"
            class="grid gap-3 md:grid-cols-2"
            aria-live="polite"
          >
            <article
              v-for="persona in requestStore.residentesEncontrados"
              :key="persona.id"
              class="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 transition-colors duration-150 hover:border-slate-300 hover:bg-white motion-reduce:transition-none sm:flex-row sm:items-center"
            >
              <div class="min-w-0">
                <h3 class="font-semibold text-slate-950">{{ nombreCompleto(persona) }}</h3>
                <p class="mt-0.5 text-sm text-slate-700">DNI: {{ persona.dni }}</p>
                <p class="text-sm text-slate-700">
                  Menú:
                  <span
                    class="inline-flex rounded-full bg-slate-200 px-2.5 py-1 font-medium text-slate-800"
                    >{{ nombreMenu(persona.tipo_menu) }}</span
                  >
                </p>
              </div>
              <button
                type="button"
                class="min-h-11 shrink-0 cursor-pointer rounded-xl border px-4 py-2.5 text-sm font-semibold transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-60"
                :class="
                  residentesAgregadosIds.has(persona.id)
                    ? 'border-slate-400 bg-white text-slate-800 hover:bg-slate-100'
                    : 'border-blue-800 bg-blue-800 text-white hover:bg-blue-900'
                "
                :disabled="requestStore.haySolicitudEnCurso || !persona.activo"
                :aria-label="
                  residentesAgregadosIds.has(persona.id)
                    ? `Quitar a ${nombreCompleto(persona)} del pedido`
                    : `Agregar a ${nombreCompleto(persona)} al pedido`
                "
                @click="
                  residentesAgregadosIds.has(persona.id)
                    ? requestStore.quitarResidente(persona.id)
                    : requestStore.agregarResidente(persona)
                "
              >
                {{
                  residentesAgregadosIds.has(persona.id) ? 'Quitar del pedido' : 'Agregar al pedido'
                }}
              </button>
            </article>
          </div>
          <EmptyState
            v-else-if="
              requestStore.busquedaResidentesRealizada &&
              !requestStore.errorValidacionBusqueda &&
              !requestStore.errorBusquedaResidentes
            "
            titulo="No se encontraron residentes"
            descripcion="Probá con otro DNI, nombre o apellido."
          />
          <div
            v-if="requestStore.paginasResidentes > 1 && !requestStore.cargandoBusquedaResidentes"
            class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4"
            aria-label="Paginación de resultados de Residentes"
          >
            <p class="text-sm text-slate-700">
              Página {{ requestStore.paginaResidentes }} de {{ requestStore.paginasResidentes }} ·
              {{ requestStore.totalResidentes }} resultados
            </p>
            <div class="flex gap-2">
              <button
                type="button"
                class="min-h-11 cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 transition-colors duration-150 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
                :disabled="requestStore.haySolicitudEnCurso || requestStore.paginaResidentes <= 1"
                @click="cambiarPaginaResidentes(requestStore.paginaResidentes - 1)"
              >
                Anterior
              </button>
              <button
                type="button"
                class="min-h-11 cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 transition-colors duration-150 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
                :disabled="
                  requestStore.haySolicitudEnCurso ||
                  requestStore.paginaResidentes >= requestStore.paginasResidentes
                "
                @click="cambiarPaginaResidentes(requestStore.paginaResidentes + 1)"
              >
                Siguiente
              </button>
            </div>
          </div>
        </section>
</template>
