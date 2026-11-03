<script setup>
/** Agrupa una etiqueta, el control del slot y su mensaje de validación. */
defineProps({
  id: { type: String, required: true },
  etiqueta: { type: String, required: true },
  error: { type: String, default: '' },
  requerido: { type: Boolean, default: false },
})
</script>

<template>
  <div class="campo" :class="{ 'campo--error': error }">
    <label :for="id">{{ etiqueta }}<span v-if="requerido" aria-hidden="true"> *</span></label>
    <slot :error-id="`${id}-error`" :tiene-error="Boolean(error)" />
    <p v-if="error" :id="`${id}-error`" class="campo__error" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.campo { display: grid; gap: 0.45rem; }
.campo label { margin: 0; color: #1f2937; font-weight: 700; }
.campo label span { color: #b91c1c; }
.campo :slotted(input), .campo :slotted(select), .campo :slotted(textarea) { width: 100%; }
.campo--error :slotted(input), .campo--error :slotted(select), .campo--error :slotted(textarea) { border-color: #b91c1c; }
.campo__error { margin: 0; color: #b91c1c; font-size: 0.875rem; }
</style>
