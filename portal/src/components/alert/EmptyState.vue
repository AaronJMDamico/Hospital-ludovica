<script setup>
/** Comunica que una sección no tiene resultados y ofrece una acción opcional. */
defineProps({
  titulo: { type: String, default: 'No hay resultados' },
  descripcion: { type: String, default: '' },
})
</script>

<template>
  <section
    class="rounded-xl border border-dashed border-gray-400 bg-gray-50 px-6 py-10 text-center text-gray-700"
    role="status"
  >
    <h2 class="m-0 text-lg font-bold text-gray-900">{{ titulo }}</h2>
    <p v-if="descripcion" class="mt-2 mb-0 text-sm text-gray-500">{{ descripcion }}</p>
    <slot />
  </section>
</template>
