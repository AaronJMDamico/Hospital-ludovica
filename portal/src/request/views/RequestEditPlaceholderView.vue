<script setup>
/** Vista provisoria para la ruta de edición hasta que se implemente el issue I13. */
</script>

<template>
  <section class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
    <h1 class="text-2xl font-bold text-slate-950">Edición de pedidos</h1>
    <p class="text-base text-slate-700">La edición de pedidos estará disponible próximamente</p>
    <!-- I13 reemplazará esta vista provisoria por la pantalla de edición. -->
    <RouterLink
      to="/pedidos"
      class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl bg-blue-800 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
    >
      Volver a pedidos
    </RouterLink>
  </section>
</template>
