<script setup>
/** Un pedido con su estado y sus cantidades pedidas y autorizadas, por separado. */
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import { formatearFecha } from '../utils/fechas'

const props = defineProps({ pedido: { type: Object, required: true } })

// Cada estado se comunica con texto, símbolo y color a la vez. Las clases de
// color van completas y exclusivas por estado: con Tailwind el orden de las
// clases en el atributo no decide cuál gana.
const ESTADOS = {
  Confirmado: {
    texto: 'Pendiente de autorización', simbolo: '⏳',
    tarjeta: 'border-l-[#b45309] bg-[#fffbeb]', chip: 'bg-[#fef3c7] text-[#78350f]',
  },
  Autorizado: {
    texto: 'Autorizado', simbolo: '✔',
    tarjeta: 'border-l-[#15803d] bg-white', chip: 'bg-[#dcfce7] text-[#14532d]',
  },
  Rechazado: {
    texto: 'Rechazado', simbolo: '✖',
    tarjeta: 'border-l-[#b91c1c] bg-white', chip: 'bg-[#fee2e2] text-[#7f1d1d]',
  },
}
const ESTADO_DESCONOCIDO = { simbolo: '•', tarjeta: 'border-l-[#9ca3af] bg-white', chip: '' }

const estado = computed(
  () => ESTADOS[props.pedido.estado] ?? { ...ESTADO_DESCONOCIDO, texto: props.pedido.estado },
)
// La API informa autorizadas = null mientras el pedido está pendiente.
const mostrar = (cantidad) => cantidad ?? '—'

const CLASE_CELDA = 'border-b border-[#e5e7eb] px-2 py-1.5 text-left whitespace-nowrap'
</script>

<template>
  <article
    class="rounded-xl border-l-[6px] p-4 shadow-[0_2px_8px_rgb(15_23_42/8%)]"
    :class="estado.tarjeta"
  >
    <header class="flex flex-wrap justify-between gap-2">
      <div>
        <h3 class="m-0 text-[1.125rem]">{{ pedido.sector.nombre }}</h3>
        <p class="m-0 mt-0.5 text-[#4b5563]">{{ formatearFecha(pedido.fecha) }}</p>
      </div>
      <div class="flex flex-wrap items-start gap-1.5">
        <span class="rounded-full px-2.5 py-1 text-[0.8125rem] font-bold" :class="estado.chip">
          <span aria-hidden="true">{{ estado.simbolo }}</span> {{ estado.texto }}
        </span>
        <span
          v-if="pedido.solo_lectura"
          class="rounded-full border border-dashed border-[#6b7280] px-2.5 py-1 text-[0.8125rem] font-bold text-[#374151]"
        >Solo lectura</span>
      </div>
    </header>

    <dl class="my-3 flex gap-8">
      <div>
        <dt class="text-[0.8125rem] text-[#4b5563]">Pedidas</dt>
        <dd class="m-0 text-[1.5rem] font-bold">{{ pedido.totales.pedidas }}</dd>
      </div>
      <div>
        <dt class="text-[0.8125rem] text-[#4b5563]">Autorizadas</dt>
                <dd class="m-0 text-[1.5rem] font-bold">{{ mostrar(pedido.totales.autorizadas) }}</dd>
      </div>
    </dl>

    <!-- Punto de entrada al detalle nominado. El texto depende del estado, y el
         pedido de un día anterior se abre igual, pero en solo lectura. -->
    <RouterLink
      :to="{ name: 'alimentacion-pedido', params: { id: pedido.id } }"
      class="mb-2 inline-flex min-h-11 items-center rounded-lg border border-[#1d4ed8] px-4 font-bold text-[#1d4ed8] focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#93c5fd]"
    >
      {{
        pedido.solo_lectura || pedido.estado === 'Rechazado'
          ? 'Ver detalle'
          : pedido.estado === 'Confirmado'
            ? 'Revisar y autorizar'
            : 'Ver y corregir'
      }}
    </RouterLink>

    <details>
      <summary class="flex min-h-11 cursor-pointer items-center font-bold text-[#1d4ed8]">Detalle por comida y menú</summary>
      <!-- Tabla con scroll horizontal propio en pantallas chicas. -->
      <div class="overflow-x-auto">
        <table class="w-full border-collapse text-[0.9375rem]">
          <thead>
            <tr>
              <th scope="col" :class="CLASE_CELDA">Comida</th>
              <th scope="col" :class="CLASE_CELDA">Menú</th>
              <th scope="col" :class="CLASE_CELDA">Pedidas</th>
              <th scope="col" :class="CLASE_CELDA">Autorizadas</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="fila in pedido.totales.por_comida_menu" :key="`${fila.tipo_comida}-${fila.tipo_menu}`">
              <td :class="CLASE_CELDA">{{ fila.tipo_comida }}</td>
              <td :class="CLASE_CELDA">{{ fila.tipo_menu }}</td>
              <td :class="CLASE_CELDA">{{ fila.pedidas }}</td>
              <td :class="CLASE_CELDA">{{ mostrar(fila.autorizadas) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </details>
  </article>
</template>
