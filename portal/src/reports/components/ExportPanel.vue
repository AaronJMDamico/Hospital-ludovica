<script setup>
/** Presenta los controles de exportación CSV del módulo de reportes. */
defineProps({
  exportando: { type: String, default: '' },
})

defineEmits(['exportar'])
</script>

<template>
  <section class="mt-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="m-0 text-lg font-bold text-slate-900">Exportar resultados</h2>
      <div class="flex flex-wrap gap-2">
        <button
          v-for="tipo in [['pedidos', 'Pedidos'], ['autorizaciones', 'Autorizaciones'], ['entregas', 'Entregas']]"
          :key="tipo[0]"
          class="min-h-11 cursor-pointer rounded-lg border border-blue-700 px-3 py-2 text-sm font-semibold text-blue-800 hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-60"
          type="button"
          :disabled="Boolean(exportando)"
          @click="$emit('exportar', tipo[0])"
        >
          {{ exportando === tipo[0] ? 'Preparando…' : `CSV ${tipo[1]}` }}
        </button>
      </div>
    </div>
    <p class="mb-0 mt-2 text-sm text-slate-500">
      La exportación usa exactamente las fechas, sector, comida, menú, estado, condición y agrupamiento seleccionados.
    </p>
  </section>
</template>
