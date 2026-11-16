<script setup>
/** Expone un indicador de carga accesible y configurable. */
defineProps({
  etiqueta: { type: String, default: 'Cargando…' },
  pequeno: { type: Boolean, default: false },
})
</script>

<template>
  <span class="inline-flex items-center gap-2.5 text-gray-700" role="status">
    <span
      class="animate-spin rounded-full border-blue-200 border-t-blue-700"
      :class="pequeno ? 'size-4 border-2' : 'size-5 border-3'"
      aria-hidden="true"
    />
    <span>{{ etiqueta }}</span>
  </span>
</template>
