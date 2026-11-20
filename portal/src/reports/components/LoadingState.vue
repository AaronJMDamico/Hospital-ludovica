<script setup>
/** Indica que la consulta de reportes está en progreso. */
</script>

<template>
  <div class="mt-5 flex min-h-28 items-center justify-center rounded-xl border border-blue-100 bg-blue-50 text-blue-800" role="status" aria-live="polite">
    <span class="inline-flex items-center gap-2 font-semibold">
      <span class="h-5 w-5 animate-spin rounded-full border-2 border-blue-700 border-t-transparent" aria-hidden="true"></span>
      Cargando reportes…
    </span>
  </div>
</template>
