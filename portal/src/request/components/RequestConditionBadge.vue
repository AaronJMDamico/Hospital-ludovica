<script setup>
/** Presenta la condición guardada de una solicitud con texto e ícono. */
import { computed } from 'vue'

const props = defineProps({
  condicion: { type: String, default: '' },
})

/** Presenta la condición del servidor con tilde en «Excepción». */
const etiqueta = computed(() => (props.condicion === 'Excepcion' ? 'Excepción' : props.condicion))

const esRegular = computed(() => etiqueta.value === 'Regular')

const clases = computed(() =>
  esRegular.value
    ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
    : 'border-amber-200 bg-amber-50 text-amber-900',
)
</script>

<template>
  <span
    class="inline-flex min-h-7 items-center gap-1 rounded-full border px-2 py-1 text-sm font-semibold"
    :class="clases"
  >
    <svg
      v-if="esRegular"
      class="size-4"
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      aria-hidden="true"
    >
      <path stroke-linecap="round" stroke-linejoin="round" d="m4 10 4 4 8-8" />
    </svg>
    <svg
      v-else
      class="size-4"
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      aria-hidden="true"
    >
      <path stroke-linecap="round" d="M10 6v5m0 3h.01M3 17h14L10 3 3 17Z" />
    </svg>
    {{ etiqueta }}
  </span>
</template>
