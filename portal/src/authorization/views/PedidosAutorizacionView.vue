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

// Clases repetidas: cada cadena va completa para que Tailwind las detecte.
// aria-pressed:* reemplaza al selector [aria-pressed='true'] del CSS anterior.
const BOTON_MODO =
  'min-h-11 cursor-pointer border-0 bg-white px-5 font-bold text-[#1d4ed8] aria-pressed:bg-[#1d4ed8] aria-pressed:text-white focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#93c5fd]'
const BOTON_PAGINADO =
  'min-h-11 cursor-pointer rounded-lg border border-[#1d4ed8] bg-white px-4 font-bold text-[#1d4ed8] focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#93c5fd] disabled:cursor-not-allowed disabled:border-[#d1d5db] disabled:text-[#9ca3af]'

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
  <section class="grid gap-4" aria-labelledby="titulo-autorizaciones">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <h1 id="titulo-autorizaciones" class="m-0 text-[length:clamp(1.5rem,4vw,2rem)]">Pedidos de los sectores</h1>
      <div class="inline-flex overflow-hidden rounded-lg border border-[#1d4ed8]" role="group" aria-label="Vista">
        <button type="button" :class="BOTON_MODO" :aria-pressed="!esSemana" @click="cambiarModo(MODOS.DIA)">Diaria</button>
        <button type="button" :class="BOTON_MODO" :aria-pressed="esSemana" @click="cambiarModo(MODOS.SEMANA)">Semanal</button>
      </div>
    </header>

    <ApiErrorNotice :error="error" :accion-reintentar="recargar" siempre-reintentar />

    <!-- Mobile first: una columna; en lg (1025px) calendario/filtros a la izquierda y pedidos a la derecha. -->
    <div class="grid gap-4 lg:grid-cols-[22rem_1fr]">
      <aside class="grid content-start gap-4">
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

      <div class="grid content-start gap-4">
        <nav class="grid grid-cols-2 items-center gap-2 md:grid-cols-[auto_1fr_auto]" aria-label="Navegación entre períodos con pedidos">
          <button type="button" :class="BOTON_PAGINADO" :disabled="!fechaAnterior" @click="irAnterior">
            ‹ {{ esSemana ? 'Semana' : 'Día' }} anterior
          </button>
          <p
            class="col-span-full row-start-1 m-0 text-[1.125rem] font-bold capitalize md:col-auto md:row-auto md:text-center"
            aria-live="polite"
          >{{ textoPeriodo }}</p>
          <button type="button" :class="BOTON_PAGINADO" :disabled="!fechaSiguiente" @click="irSiguiente">
            {{ esSemana ? 'Semana' : 'Día' }} siguiente ›
          </button>
        </nav>

        <p v-if="periodoSoloLectura" class="m-0 rounded-lg bg-[#e5e7eb] px-4 py-3 text-[#1f2937]" role="note">
          Período anterior: se muestra en modo solo lectura. No se pueden autorizar ni rechazar estos pedidos.
        </p>

        <p v-if="cargandoPedidos" class="m-0 rounded-xl bg-white p-6 text-center text-[#374151]" role="status">Cargando pedidos…</p>

        <p v-else-if="sinCargas && !seleccionada" class="m-0 rounded-xl bg-white p-6 text-center text-[#374151]" role="status">
          No hay pedidos registrados para los filtros elegidos en el mes visible. Probá con otro mes o limpiá los filtros.
        </p>
        <p v-else-if="sinCargas && !hayPedidos" class="m-0 rounded-xl bg-white p-6 text-center text-[#374151]" role="status">
          No hay pedidos para este período con los filtros elegidos.
        </p>

        <ul v-else-if="hayPedidos" class="m-0 grid list-none gap-3 p-0">
          <li v-for="pedido in pedidos" :key="pedido.id">
            <TarjetaPedido :pedido="pedido" />
          </li>
        </ul>

        <nav v-if="meta.paginas > 1" class="flex flex-wrap items-center justify-between gap-3" aria-label="Paginación de pedidos">
          <button type="button" :class="BOTON_PAGINADO" :disabled="meta.pagina <= 1 || cargandoPedidos" @click="irAPagina(meta.pagina - 1)">‹ Anterior</button>
          <span>Página {{ meta.pagina }} de {{ meta.paginas }} ({{ meta.total }} pedidos)</span>
          <button type="button" :class="BOTON_PAGINADO" :disabled="meta.pagina >= meta.paginas || cargandoPedidos" @click="irAPagina(meta.pagina + 1)">Siguiente ›</button>
        </nav>
      </div>
    </div>
  </section>
</template>
