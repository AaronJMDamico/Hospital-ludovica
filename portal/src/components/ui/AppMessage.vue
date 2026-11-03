<script setup>
import { computed } from 'vue'

/** Presenta un mensaje breve con semántica y color según su propósito. */
const props = defineProps({
  tipo: {
    type: String,
    default: 'info',
    validator: (valor) => ['info', 'confirmacion', 'advertencia', 'error'].includes(valor),
  },
  titulo: { type: String, default: '' },
})

const role = computed(() => (props.tipo === 'error' ? 'alert' : 'status'))
</script>

<template>
  <section class="mensaje" :class="`mensaje--${tipo}`" :role="role" aria-live="polite">
    <h2 v-if="titulo" class="mensaje__titulo">{{ titulo }}</h2>
    <slot />
  </section>
</template>

<style scoped>
.mensaje { padding: 0.875rem 1rem; border: 1px solid; border-radius: 0.5rem; }
.mensaje__titulo { margin: 0 0 0.25rem; font-size: 1rem; font-weight: 700; }
.mensaje--info { color: #1e40af; background: #eff6ff; border-color: #bfdbfe; }
.mensaje--confirmacion { color: #065f46; background: #ecfdf5; border-color: #a7f3d0; }
.mensaje--advertencia { color: #92400e; background: #fffbeb; border-color: #fcd34d; }
.mensaje--error { color: #991b1b; background: #fef2f2; border-color: #fecaca; }
</style>
