<script setup>
/** Presenta una comida del pedido y sus solicitudes, plegables cuando son muchas. */
import { computed } from 'vue'
import RequestMealList from './RequestMealList.vue'

const props = defineProps({
  comida: { type: String, required: true },
  solicitudes: { type: Array, required: true },
  mostrarAutorizacion: { type: Boolean, default: false },
})

const idTitulo = computed(() => `comida-${props.comida.toLocaleLowerCase('es-AR')}`)
const conteo = computed(() =>
  props.solicitudes.length === 1 ? '1 solicitud' : `${props.solicitudes.length} solicitudes`,
)
const plegable = computed(() => props.solicitudes.length > 12)
</script>

<template>
  <section
    class="grid min-w-0 gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"
    :aria-labelledby="idTitulo"
  >
    <details v-if="plegable" open class="group overflow-hidden rounded-xl border border-slate-200">
      <summary
        class="flex min-h-11 cursor-pointer flex-wrap items-center justify-between gap-2 bg-white px-3 py-3 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
      >
        <h2 :id="idTitulo" class="m-0 text-lg font-bold text-slate-950">{{ comida }}</h2>
        <span class="flex items-center gap-2 text-sm font-medium text-slate-700">
          {{ conteo }}
          <svg
            class="size-4 transition-transform duration-150 group-open:rotate-180 motion-reduce:transition-none"
            viewBox="0 0 20 20"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            aria-hidden="true"
          >
            <path stroke-linecap="round" stroke-linejoin="round" d="m5 8 5 5 5-5" />
          </svg>
        </span>
      </summary>
      <div class="border-t border-slate-200 p-3">
        <RequestMealList
          :solicitudes="solicitudes"
          :mostrar-autorizacion="mostrarAutorizacion"
        />
      </div>
    </details>

    <template v-else>
      <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 :id="idTitulo" class="m-0 text-lg font-bold text-slate-950">{{ comida }}</h2>
        <span class="text-sm font-medium text-slate-700">{{ conteo }}</span>
      </div>
      <RequestMealList :solicitudes="solicitudes" :mostrar-autorizacion="mostrarAutorizacion" />
    </template>
  </section>
</template>
