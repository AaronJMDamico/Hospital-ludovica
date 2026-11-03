<script setup>
/** Comunica que una sección no tiene resultados y ofrece una acción opcional. */
defineProps({
  titulo: { type: String, default: 'No hay resultados' },
  descripcion: { type: String, default: '' },
})
</script>

<template>
  <section class="vacio" role="status">
    <h2>{{ titulo }}</h2>
    <p v-if="descripcion">{{ descripcion }}</p>
    <slot />
  </section>
</template>

<style scoped>
.vacio { padding: 2.5rem 1.5rem; border: 1px dashed #9ca3af; border-radius: 0.75rem; text-align: center; color: #374151; background: #f9fafb; }
.vacio h2 { margin: 0; font-size: 1.125rem; }
.vacio p { margin: 0.5rem 0 0; color: #6b7280; }
</style>
