<script setup>
/** Renderiza tarjetas de indicadores calculadas por la vista orquestadora. */
defineProps({
  indicadores: { type: Array, required: true },
})
</script>

<template>
  <section class="mt-5 grid gap-3 sm:grid-cols-2 md:grid-cols-2 lg:grid-cols-4" aria-label="Indicadores del período">
    <article v-for="indicador in indicadores" :key="indicador[0]" class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <p class="m-0 text-sm text-slate-500">{{ indicador[0] }}</p>
      <p class="mb-0 mt-1 text-2xl font-bold" :class="indicador[2]">{{ indicador[1] }}</p>
    </article>
  </section>
</template>
