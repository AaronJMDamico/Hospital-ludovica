<script setup>
/**
 * VISTA pura: cantidades pedidas y autorizadas SEPARADAS (consigna). No tiene
 * ningún input: los totales no se pueden cargar a mano, solo se muestran.
 */
const props = defineProps({
  totalesServidor: { type: Object, required: true }, // pedido.totales (lo guardado)
  vista: { type: Object, required: true }, // salida de calcularTotales (lo que quedaría)
  mostrarVista: { type: Boolean, default: false }, // solo mientras se edita
})

// La API informa autorizadas = null mientras el pedido está pendiente.
const mostrar = (n) => n ?? '—'
// Cruza lo guardado con la vista previa por "comida|menú".
const filaVista = (f) =>
  props.vista.porComidaMenu.find((v) => v.tipo_comida === f.tipo_comida && v.tipo_menu === f.tipo_menu)

const CELDA = 'border-b border-[#e5e7eb] px-2 py-1.5 text-left whitespace-nowrap'
</script>

<template>
  <section class="rounded-xl bg-white p-4 shadow-[0_2px_8px_rgb(15_23_42/8%)]" aria-labelledby="titulo-totales">
    <h2 id="titulo-totales" class="m-0 mb-3 text-lg font-bold">Totales del pedido</h2>

    <dl class="mb-3 flex flex-wrap gap-x-8 gap-y-2">
      <div>
        <dt class="text-[0.8125rem] text-[#4b5563]">Pedidas</dt>
        <dd class="m-0 text-2xl font-bold">{{ totalesServidor.pedidas }}</dd>
      </div>
      <div>
        <dt class="text-[0.8125rem] text-[#4b5563]">Autorizadas (guardadas)</dt>
        <dd class="m-0 text-2xl font-bold">{{ mostrar(totalesServidor.autorizadas) }}</dd>
      </div>
      <div v-if="mostrarVista">
        <dt class="text-[0.8125rem] text-[#4b5563]">Quedarían autorizadas</dt>
        <dd class="m-0 text-2xl font-bold text-[#1d4ed8]">
          {{ vista.total.autorizadas }} de {{ vista.total.pedidas }}
        </dd>
      </div>
      <div v-if="mostrarVista">
        <dt class="text-[0.8125rem] text-[#4b5563]">Regulares / Excepciones autorizadas</dt>
        <dd class="m-0 text-2xl font-bold">
          {{ vista.total.regularesAutorizadas }} / {{ vista.total.excepcionesAutorizadas }}
        </dd>
      </div>
    </dl>

    <!-- Tabla con scroll horizontal propio en pantallas chicas (consigna responsive). -->
    <div class="overflow-x-auto">
      <table class="w-full border-collapse text-[0.9375rem]">
        <thead>
          <tr>
            <th scope="col" :class="CELDA">Comida</th>
            <th scope="col" :class="CELDA">Menú</th>
            <th scope="col" :class="CELDA">Pedidas</th>
            <th scope="col" :class="CELDA">Autorizadas (guardadas)</th>
            <th v-if="mostrarVista" scope="col" :class="CELDA">Quedarían</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="f in totalesServidor.por_comida_menu" :key="`${f.tipo_comida}-${f.tipo_menu}`">
            <td :class="CELDA">{{ f.tipo_comida }}</td>
            <td :class="CELDA">{{ f.tipo_menu }}</td>
            <td :class="CELDA">{{ f.pedidas }}</td>
            <td :class="CELDA">{{ mostrar(f.autorizadas) }}</td>
            <td v-if="mostrarVista" :class="[CELDA, 'font-bold text-[#1d4ed8]']">
              {{ filaVista(f)?.autorizadas ?? 0 }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
