<script setup>
/** Vista provisoria del detalle, que será reemplazada en el punto 2 de I13. */
import { RouterLink } from 'vue-router'
import { rutaHistorialPedidos } from '@/request/routes'
</script>

<template>
  <section class="mx-auto grid max-w-3xl gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
    <h1 class="m-0 text-2xl font-bold text-slate-950">Detalle del pedido</h1>
    <p class="m-0 text-base text-slate-700">
      El detalle del pedido estará disponible próximamente
    </p>
    <RouterLink
      :to="rutaHistorialPedidos()"
      class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl bg-blue-700 px-4 py-2 font-semibold text-white hover:bg-blue-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
    >
      Volver al historial
    </RouterLink>
  </section>
</template>
