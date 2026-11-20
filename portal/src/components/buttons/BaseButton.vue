<script setup>
defineProps({
  /** Tipo de botón HTML: 'button' | 'submit' | 'reset'. */
  type: {
    type: String,
    default: 'button',
  },
  /** Variante visual: 'primary' | 'secondary' | 'danger'. */
  variant: {
    type: String,
    default: 'primary',
  },
  /** Deshabilita la interacción del botón. */
  disabled: {
    type: Boolean,
    default: false,
  },
  /** Muestra el estado de carga y deshabilita el botón. */
  loading: {
    type: Boolean,
    default: false,
  },
  /** Texto opcional mientras `loading` es true. */
  loadingText: {
    type: String,
    default: 'Procesando…',
  },
  /** Si es true, ocupa el 100% del ancho disponible. */
  fullWidth: {
    type: Boolean,
    default: false,
  },
})

const CLASES_VARIANTE = {
  primary: 'text-white bg-blue-600 hover:bg-blue-700 focus:ring-blue-300',
  secondary:
    'text-gray-700 bg-white border border-gray-300 hover:bg-gray-50 focus:ring-gray-200',
  danger: 'text-white bg-red-600 hover:bg-red-700 focus:ring-red-300',
}
</script>

<template>
  <button
    :type="type"
    :disabled="disabled || loading"
    class="inline-flex min-h-11 items-center justify-center font-medium rounded-lg text-sm px-5 py-2.5 text-center focus:ring-4 focus:outline-none cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed transition-colors"
    :class="[CLASES_VARIANTE[variant] ?? CLASES_VARIANTE.primary, { 'w-full': fullWidth }]"
  >
    <span v-if="loading">{{ loadingText }}</span>
    <slot v-else />
  </button>
</template>
