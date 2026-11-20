<script setup>
/** Presenta si una solicitud fue autorizada, con texto e ícono y sin depender del color. */
defineProps({
  autorizada: { type: Boolean, default: null },
})
</script>

<template>
  <span
    v-if="autorizada === true"
    class="inline-flex min-h-7 items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2 py-1 text-sm font-semibold text-blue-800"
  >
    <svg class="size-4" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <path stroke-linecap="round" stroke-linejoin="round" d="m4 10 4 4 8-8" />
    </svg>
    Autorizada
  </span>
  <span
    v-else-if="autorizada === false"
    class="inline-flex min-h-7 items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2 py-1 text-sm font-semibold text-slate-700"
  >
    <svg class="size-4" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
      <path stroke-linecap="round" d="m5 5 10 10M15 5 5 15" />
    </svg>
    No autorizada
  </span>
  <span v-else class="text-sm text-slate-700">
    <span aria-hidden="true">—</span>
    <span class="sr-only">sin información de autorización</span>
  </span>
</template>
