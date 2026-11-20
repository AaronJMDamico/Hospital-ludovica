<script setup>
/** Muestra el estado del pedido con el mismo texto, color e ícono del historial. */
import { computed } from 'vue'

const props = defineProps({
  estado: { type: String, default: '' },
})

const clases = computed(() => {
  const porEstado = {
    Confirmado: 'border-blue-200 bg-blue-50 text-blue-800',
    Autorizado: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    Rechazado: 'border-red-200 bg-red-50 text-red-800',
  }
  return porEstado[props.estado] ?? 'border-slate-200 bg-slate-50 text-slate-700'
})
</script>

<template>
  <span
    class="inline-flex min-h-8 items-center gap-1.5 rounded-full border px-2.5 text-sm font-semibold"
    :class="clases"
  >
    <svg
      v-if="estado === 'Autorizado'"
      class="size-4"
      viewBox="0 0 20 20"
      fill="currentColor"
      aria-hidden="true"
    >
      <path
        fill-rule="evenodd"
        d="M16.704 5.29a1 1 0 0 1 .006 1.414l-7.2 7.26a1 1 0 0 1-1.42.003l-3.8-3.78a1 1 0 1 1 1.41-1.42l3.09 3.073 6.494-6.546a1 1 0 0 1 1.42-.004Z"
        clip-rule="evenodd"
      />
    </svg>
    <svg
      v-else-if="estado === 'Rechazado'"
      class="size-4"
      viewBox="0 0 20 20"
      fill="currentColor"
      aria-hidden="true"
    >
      <path
        d="M6.28 5.22a.75.75 0 0 0-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 1 0 1.06 1.06L10 11.06l3.72 3.72a.75.75 0 0 0 1.06-1.06L11.06 10l3.72-3.72a.75.75 0 0 0-1.06-1.06L10 8.94 6.28 5.22Z"
      />
    </svg>
    <svg
      v-else
      class="size-4"
      viewBox="0 0 20 20"
      fill="currentColor"
      aria-hidden="true"
    >
      <path
        d="M10 2.5a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15Zm3.28 5.78-3.75 4a.75.75 0 0 1-1.08.02l-1.75-1.75a.75.75 0 1 1 1.06-1.06l1.2 1.2 3.23-3.45a.75.75 0 0 1 1.09 1.04Z"
      />
    </svg>
    {{ estado }}
  </span>
</template>
