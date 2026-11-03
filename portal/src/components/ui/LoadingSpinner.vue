<script setup>
/** Expone un indicador de carga accesible y configurable. */
defineProps({
  etiqueta: { type: String, default: 'Cargando…' },
  pequeno: { type: Boolean, default: false },
})
</script>

<template>
  <span class="carga" role="status">
    <span class="carga__rueda" :class="{ 'carga__rueda--pequena': pequeno }" aria-hidden="true" />
    <span>{{ etiqueta }}</span>
  </span>
</template>

<style scoped>
.carga { display: inline-flex; align-items: center; gap: 0.65rem; color: #374151; }
.carga__rueda { width: 1.25rem; height: 1.25rem; border: 3px solid #bfdbfe; border-top-color: #1d4ed8; border-radius: 50%; animation: girar 0.75s linear infinite; }
.carga__rueda--pequena { width: 1rem; height: 1rem; border-width: 2px; }
@keyframes girar { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .carga__rueda { animation-duration: 1.8s; } }
</style>
