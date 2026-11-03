<script setup>
defineProps({
  /** Variante visual: 'error' | 'warning' | 'success' | 'info'. */
  variant: {
    type: String,
    default: 'error',
  },
})

const CLASES_VARIANTE = {
  error: 'text-red-800 bg-red-50 border-red-200',
  warning: 'text-amber-800 bg-amber-50 border-amber-200',
  success: 'text-green-800 bg-green-50 border-green-200',
  info: 'text-blue-800 bg-blue-50 border-blue-200',
}
</script>

<template>
  <div
    class="p-3.5 text-sm rounded-lg border"
    :class="CLASES_VARIANTE[variant] ?? CLASES_VARIANTE.error"
    role="alert"
  >
    <slot />
  </div>
</template>
