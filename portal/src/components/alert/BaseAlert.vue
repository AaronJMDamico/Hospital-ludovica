<script setup>
import { computed } from 'vue'

/** Presenta un aviso o mensaje contextual con semántica y color según su propósito. */
const props = defineProps({
  /** Variante visual: 'error' | 'warning' | 'success' | 'info' (o sus equivalentes en español). */
  variant: {
    type: String,
    default: '',
  },
  tipo: {
    type: String,
    default: 'error',
  },
  title: {
    type: String,
    default: '',
  },
  titulo: {
    type: String,
    default: '',
  },
})

const CLASES_VARIANTE = {
  error: 'text-red-800 bg-red-50 border-red-200',
  warning: 'text-amber-800 bg-amber-50 border-amber-200',
  advertencia: 'text-amber-800 bg-amber-50 border-amber-200',
  success: 'text-green-800 bg-green-50 border-green-200',
  confirmacion: 'text-green-800 bg-green-50 border-green-200',
  info: 'text-blue-800 bg-blue-50 border-blue-200',
}

const varianteActiva = computed(() => props.variant || props.tipo || 'error')
const tituloActivo = computed(() => props.title || props.titulo)
const rol = computed(() => (varianteActiva.value === 'error' ? 'alert' : 'status'))
</script>

<template>
  <div
    class="rounded-lg border p-3.5 text-sm"
    :class="CLASES_VARIANTE[varianteActiva] ?? CLASES_VARIANTE.error"
    :role="rol"
    aria-live="polite"
  >
    <h2 v-if="tituloActivo" class="mb-1 text-base font-bold">
      {{ tituloActivo }}
    </h2>
    <slot />
  </div>
</template>
