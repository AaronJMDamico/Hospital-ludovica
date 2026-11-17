<script setup>
/** Un pedido con su estado y sus cantidades pedidas y autorizadas, por separado. */
import { computed } from 'vue'
import { formatearFecha } from '../utils/fechas'

const props = defineProps({ pedido: { type: Object, required: true } })

// Cada estado se comunica con texto, símbolo y color a la vez.
const ESTADOS = {
  Confirmado: { texto: 'Pendiente de autorización', simbolo: '⏳', clase: 'pendiente' },
  Autorizado: { texto: 'Autorizado', simbolo: '✔', clase: 'autorizado' },
  Rechazado: { texto: 'Rechazado', simbolo: '✖', clase: 'rechazado' },
}
const estado = computed(
  () => ESTADOS[props.pedido.estado] ?? { texto: props.pedido.estado, simbolo: '•', clase: 'otro' },
)
// La API informa autorizadas = null mientras el pedido está pendiente.
const mostrar = (cantidad) => cantidad ?? '—'
</script>

<template>
  <article class="pedido" :class="`pedido--${estado.clase}`">
    <header class="pedido__cabecera">
      <div>
        <h3>{{ pedido.sector.nombre }}</h3>
        <p class="pedido__fecha">{{ formatearFecha(pedido.fecha) }}</p>
      </div>
      <div class="pedido__etiquetas">
        <span class="chip" :class="`chip--${estado.clase}`"><span aria-hidden="true">{{ estado.simbolo }}</span> {{ estado.texto }}</span>
        <span v-if="pedido.solo_lectura" class="chip chip--lectura">Solo lectura</span>
      </div>
    </header>

    <dl class="pedido__totales">
      <div><dt>Pedidas</dt><dd>{{ pedido.totales.pedidas }}</dd></div>
      <div><dt>Autorizadas</dt><dd>{{ mostrar(pedido.totales.autorizadas) }}</dd></div>
    </dl>

    <details class="pedido__detalle">
      <summary>Detalle por comida y menú</summary>
      <div class="pedido__tabla">
        <table>
          <thead>
            <tr><th scope="col">Comida</th><th scope="col">Menú</th><th scope="col">Pedidas</th><th scope="col">Autorizadas</th></tr>
          </thead>
          <tbody>
            <tr v-for="fila in pedido.totales.por_comida_menu" :key="`${fila.tipo_comida}-${fila.tipo_menu}`">
              <td>{{ fila.tipo_comida }}</td>
              <td>{{ fila.tipo_menu }}</td>
              <td>{{ fila.pedidas }}</td>
              <td>{{ mostrar(fila.autorizadas) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </details>
  </article>
</template>

<style scoped>
.pedido { padding: 1rem; border-radius: 0.75rem; border-left: 6px solid #9ca3af; background: #fff; box-shadow: 0 2px 8px rgb(15 23 42 / 8%); }
.pedido--pendiente { border-left-color: #b45309; background: #fffbeb; }
.pedido--autorizado { border-left-color: #15803d; }
.pedido--rechazado { border-left-color: #b91c1c; }
.pedido__cabecera { display: flex; flex-wrap: wrap; gap: 0.5rem; justify-content: space-between; }
h3 { margin: 0; font-size: 1.125rem; }
.pedido__fecha { margin: 0.125rem 0 0; color: #4b5563; }
.pedido__etiquetas { display: flex; flex-wrap: wrap; gap: 0.375rem; align-items: flex-start; }
.chip { padding: 0.25rem 0.625rem; border-radius: 999px; font-size: 0.8125rem; font-weight: 700; }
.chip--pendiente { background: #fef3c7; color: #78350f; }
.chip--autorizado { background: #dcfce7; color: #14532d; }
.chip--rechazado { background: #fee2e2; color: #7f1d1d; }
.chip--lectura { border: 1px dashed #6b7280; color: #374151; }
.pedido__totales { display: flex; gap: 2rem; margin: 0.75rem 0; }
.pedido__totales dt { font-size: 0.8125rem; color: #4b5563; }
.pedido__totales dd { margin: 0; font-size: 1.5rem; font-weight: 700; }
summary { min-height: 2.75rem; display: flex; align-items: center; color: #1d4ed8; font-weight: 700; cursor: pointer; }
.pedido__tabla { overflow-x: auto; } /* tabla con scroll horizontal propio en pantallas chicas */
table { width: 100%; border-collapse: collapse; font-size: 0.9375rem; }
th, td { padding: 0.375rem 0.5rem; text-align: left; border-bottom: 1px solid #e5e7eb; white-space: nowrap; }
</style>
