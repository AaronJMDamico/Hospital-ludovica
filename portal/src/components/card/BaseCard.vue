<script setup>
defineProps({
  /** Clase de ancho máximo opcional para la tarjeta. */
  maxWidthClass: {
    type: String,
    default: 'sm:max-w-md',
  },
})
</script>

<template>
  <div
    class="w-full bg-white rounded-xl shadow-md border border-gray-100"
    :class="maxWidthClass"
  >
    <div class="p-6 space-y-5 sm:p-8">
      <slot />
    </div>
  </div>
</template>
