<script setup>
/**
 * Pantalla principal del Servicio de Alimentación: calendario + filtros a la
 * izquierda y pedidos del día o de la semana a la derecha. Solo compone: el
 * estado y las consultas están en usePedidosAutorizacion.
 */
import { computed, onMounted } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import CalendarioPedidos from '../components/CalendarioPedidos.vue'
import FiltrosPedidos from '../components/FiltrosPedidos.vue'
import TarjetaPedido from '../components/TarjetaPedido.vue'
import { MODOS, usePedidosAutorizacion } from '../composables/usePedidosAutorizacion'
import { desdeIso, formatearFecha } from '../utils/fechas'

const {
  modo, hoy, mes, fechasConPedidos, seleccionada, filtros, catalogos, pedidos, meta,
  cargandoCalendario, cargandoPedidos, error, rango, periodoSoloLectura,
  fechaAnterior, fechaSiguiente,
  iniciar, recargar, limpiarFiltros, seleccionarFecha, cambiarModo, cambiarMes,
  irAnterior, irSiguiente, irAPagina,
} = usePedidosAutorizacion()

onMounted(iniciar)

/** Mezcla los filtros nuevos en el objeto reactivo del controlador. */
function actualizarFiltros(nuevos) {
  Object.assign(filtros, nuevos)
}

const esSemana = computed(() => modo.value === MODOS.SEMANA)

const textoPeriodo = computed(() => {
  if (!rango.value) return 'Sin período seleccionado'
  if (esSemana.value) {
    return `Semana del ${formatearFecha(rango.value.desde)} al ${formatearFecha(rango.value.hasta)}`
  }
  const dia = new Intl.DateTimeFormat('es-AR', { weekday: 'long' }).format(desdeIso(rango.value.desde))
  return `${dia} ${formatearFecha(rango.value.desde)}`
})

const hayPedidos = computed(() => pedidos.value.length > 0)
const sinCargas = computed(() => !cargandoPedidos.value && !cargandoCalendario.value && !error.value)
</script>

<template>
  <section class="autorizaciones" aria-labelledby="titulo-autorizaciones">
    <header class="autorizaciones__cabecera">
      <h1 id="titulo-autorizaciones">Pedidos de los sectores</h1>
      <div class="modo" role="group" aria-label="Vista">
        <button type="button" :aria-pressed="!esSemana" @click="cambiarModo(MODOS.DIA)">Diaria</button>
        <button type="button" :aria-pressed="esSemana" @click="cambiarModo(MODOS.SEMANA)">Semanal</button>
      </div>
    </header>

    <ApiErrorNotice :error="error" :accion-reintentar="recargar" siempre-reintentar />

    <div class="autorizaciones__cuerpo">
      <aside class="autorizaciones__lateral">
        <CalendarioPedidos
          :anio="mes.anio"
          :mes="mes.mes"
          :fechas="fechasConPedidos"
          :seleccionada="seleccionada"
          :hoy="hoy"
          :resaltar-semana="esSemana"
          :cargando="cargandoCalendario"
          @seleccionar="seleccionarFecha"
          @cambiar-mes="cambiarMes"
        />
        <FiltrosPedidos
          :model-value="filtros"
          :sectores="catalogos.sectores"
          :tipos-comida="catalogos.tiposComida"
          :tipos-menu="catalogos.tiposMenu"
          @update:model-value="actualizarFiltros"
          @limpiar="limpiarFiltros"
        />
      </aside>

      <div class="autorizaciones__principal">
        <nav class="periodo" aria-label="Navegación entre períodos con pedidos">
          <button type="button" :disabled="!fechaAnterior" @click="irAnterior">
            ‹ {{ esSemana ? 'Semana' : 'Día' }} anterior
          </button>
          <p class="periodo__texto" aria-live="polite">{{ textoPeriodo }}</p>
          <button type="button" :disabled="!fechaSiguiente" @click="irSiguiente">
            {{ esSemana ? 'Semana' : 'Día' }} siguiente ›
          </button>
        </nav>

        <p v-if="periodoSoloLectura" class="aviso-lectura" role="note">
          Período anterior: se muestra en modo solo lectura. No se pueden autorizar ni rechazar estos pedidos.
        </p>

        <p v-if="cargandoPedidos" class="estado" role="status">Cargando pedidos…</p>

        <p v-else-if="sinCargas && !seleccionada" class="estado" role="status">
          No hay pedidos registrados para los filtros elegidos en el mes visible. Probá con otro mes o limpiá los filtros.
        </p>
        <p v-else-if="sinCargas && !hayPedidos" class="estado" role="status">
          No hay pedidos para este período con los filtros elegidos.
        </p>

        <ul v-else-if="hayPedidos" class="lista">
          <li v-for="pedido in pedidos" :key="pedido.id">
            <TarjetaPedido :pedido="pedido" />
          </li>
        </ul>

        <nav v-if="meta.paginas > 1" class="paginacion" aria-label="Paginación de pedidos">
          <button type="button" :disabled="meta.pagina <= 1 || cargandoPedidos" @click="irAPagina(meta.pagina - 1)">‹ Anterior</button>
          <span>Página {{ meta.pagina }} de {{ meta.paginas }} ({{ meta.total }} pedidos)</span>
          <button type="button" :disabled="meta.pagina >= meta.paginas || cargandoPedidos" @click="irAPagina(meta.pagina + 1)">Siguiente ›</button>
        </nav>
      </div>
    </div>
  </section>
</template>

<style scoped>
.autorizaciones { display: grid; gap: 1rem; }
.autorizaciones__cabecera { display: flex; flex-wrap: wrap; gap: 0.75rem; align-items: center; justify-content: space-between; }
h1 { margin: 0; font-size: clamp(1.5rem, 4vw, 2rem); }
.modo { display: inline-flex; border: 1px solid #1d4ed8; border-radius: 0.5rem; overflow: hidden; }
.modo button { min-height: 2.75rem; padding: 0 1.25rem; border: 0; background: #fff; color: #1d4ed8; font-weight: 700; cursor: pointer; }
.modo button[aria-pressed='true'] { background: #1d4ed8; color: #fff; }
/* Mobile first: una columna; calendario y filtros arriba. */
.autorizaciones__cuerpo { display: grid; gap: 1rem; }
.autorizaciones__lateral, .autorizaciones__principal { display: grid; gap: 1rem; align-content: start; }
.periodo { display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; align-items: center; }
.periodo__texto { grid-column: 1 / -1; grid-row: 1; margin: 0; font-size: 1.125rem; font-weight: 700; text-transform: capitalize; }
.periodo button, .paginacion button { min-height: 2.75rem; padding: 0 1rem; border: 1px solid #1d4ed8; border-radius: 0.5rem; background: #fff; color: #1d4ed8; font-weight: 700; cursor: pointer; }
.periodo button:disabled, .paginacion button:disabled { border-color: #d1d5db; color: #9ca3af; cursor: not-allowed; }
.aviso-lectura { margin: 0; padding: 0.75rem 1rem; border-radius: 0.5rem; background: #e5e7eb; color: #1f2937; }
.estado { margin: 0; padding: 1.5rem; border-radius: 0.75rem; background: #fff; text-align: center; color: #374151; }
.lista { display: grid; gap: 0.75rem; margin: 0; padding: 0; list-style: none; }
.paginacion { display: flex; flex-wrap: wrap; gap: 0.75rem; align-items: center; justify-content: space-between; }
button:focus-visible { outline: 3px solid #93c5fd; outline-offset: 2px; }
/* Tablet y escritorio: calendario/filtros a la izquierda, pedidos a la derecha. */
@media (min-width: 768px) {
  .periodo { grid-template-columns: auto 1fr auto; }
  .periodo__texto { grid-column: auto; grid-row: auto; text-align: center; }
}
@media (min-width: 1025px) {
  .autorizaciones__cuerpo { grid-template-columns: 22rem 1fr; }
}
</style>
