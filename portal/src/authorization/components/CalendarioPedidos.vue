<script setup>
/**
 * Calendario mensual propio. Solo dibuja: recibe qué días tienen pedidos y
 * avisa con eventos cuando el usuario elige un día o cambia de mes.
 */
import { computed } from 'vue'
import { NOMBRES_MES, diasDeGrilla, domingoDe, formatearFecha, lunesDe } from '../utils/fechas'

const props = defineProps({
  anio: { type: Number, required: true },
  mes: { type: Number, required: true }, // 1-12
  fechas: { type: Object, default: () => ({}) }, // { 'AAAA-MM-DD': { pendientes, solo_lectura, ... } }
  seleccionada: { type: String, default: null },
  hoy: { type: String, required: true },
  resaltarSemana: { type: Boolean, default: false },
  cargando: { type: Boolean, default: false },
})
defineEmits(['seleccionar', 'cambiar-mes'])

const DIAS_SEMANA = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
const tituloMes = computed(() => `${NOMBRES_MES[props.mes - 1]} ${props.anio}`)

// Cada cadena va completa para que Tailwind detecte las clases.
const BOTON_NAV =
  'min-h-11 min-w-11 cursor-pointer rounded-lg border border-[#9ca3af] bg-white text-[1.25rem] focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#93c5fd]'
const DIA_BASE =
  'relative min-h-11 cursor-pointer rounded-lg border font-bold focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#93c5fd] disabled:cursor-not-allowed disabled:bg-transparent disabled:font-normal disabled:text-[#9ca3af]'

/**
 * Clases que cambian según el estado del día. Con Tailwind el orden de las
 * clases en el atributo no decide cuál gana, así que fondo y borde se eligen
 * una sola vez (elegido > semana > normal; hoy > solo lectura > sin borde).
 */
function clasesDia({ iso, delMes, info, enSemana }) {
  const fondo =
    iso === props.seleccionada
      ? 'bg-[#1d4ed8] text-white'
      : enSemana
        ? 'bg-[#dbeafe] text-[#1e3a8a]'
        : 'bg-[#eff6ff] text-[#1e3a8a]'
  const borde =
    iso === props.hoy
      ? 'border-[#1d4ed8] shadow-[inset_0_0_0_1px_#1d4ed8]'
      : info?.solo_lectura
        ? 'border-[#6b7280]'
        : 'border-transparent'
  return [fondo, borde, info?.solo_lectura && 'border-dashed', !delMes && 'opacity-60']
}

// En modo semana se resalta la semana completa del día elegido.
const semana = computed(() =>
  props.resaltarSemana && props.seleccionada
    ? { desde: lunesDe(props.seleccionada), hasta: domingoDe(props.seleccionada) }
    : null,
)

const dias = computed(() =>
  diasDeGrilla(props.anio, props.mes).map((iso) => ({
    iso,
    numero: Number(iso.slice(8)),
    delMes: Number(iso.slice(5, 7)) === props.mes,
    info: props.fechas[iso] ?? null,
    enSemana: Boolean(semana.value && iso >= semana.value.desde && iso <= semana.value.hasta),
  })),
)

/** Texto para lectores de pantalla: no depende del color ni de la posición. */
function etiqueta({ iso, info }) {
  if (!info) return `${formatearFecha(iso)}: sin pedidos`
  const partes = [`${formatearFecha(iso)}: ${info.pedidos} pedido(s)`]
  if (info.pendientes) partes.push(`${info.pendientes} pendiente(s) de autorización`)
  if (info.solo_lectura) partes.push('solo lectura')
  return partes.join(', ')
}
</script>

<template>
  <section
    class="rounded-xl bg-white p-4 shadow-[0_2px_8px_rgb(15_23_42/8%)]"
    aria-labelledby="calendario-titulo"
    :aria-busy="cargando"
  >
    <header class="mb-3 flex items-center justify-between">
      <button type="button" :class="BOTON_NAV" aria-label="Mes anterior" @click="$emit('cambiar-mes', -1)">‹</button>
      <h2 id="calendario-titulo" class="m-0 text-[1.125rem]" aria-live="polite">{{ tituloMes }}</h2>
      <button type="button" :class="BOTON_NAV" aria-label="Mes siguiente" @click="$emit('cambiar-mes', 1)">›</button>
    </header>
    <p v-if="cargando" class="m-0 mb-2 text-[0.875rem] text-[#1e3a8a]" role="status">Actualizando calendario…</p>
    <div class="grid grid-cols-7 gap-1">
      <span
        v-for="d in DIAS_SEMANA"
        :key="d"
        class="text-center text-[0.75rem] font-bold text-[#4b5563]"
        aria-hidden="true"
      >{{ d }}</span>
      <!-- Los días sin pedidos están deshabilitados: solo se navega entre fechas con datos. -->
      <button
        v-for="dia in dias"
        :key="dia.iso"
        type="button"
        :class="[DIA_BASE, clasesDia(dia)]"
        :disabled="!dia.info"
        :aria-pressed="dia.iso === seleccionada"
        :aria-label="etiqueta(dia)"
        @click="$emit('seleccionar', dia.iso)"
      >
        <span>{{ dia.numero }}</span>
        <!-- El número de pendientes se muestra como texto, no solo con color. -->
        <span
          v-if="dia.info?.pendientes"
          class="absolute top-px right-0.5 min-w-[1.1rem] rounded-full bg-[#b45309] px-[0.2rem] text-[0.7rem] leading-[1.1rem] text-white"
          aria-hidden="true"
        >{{ dia.info.pendientes }}</span>
      </button>
    </div>

    <ul class="m-0 mt-3 list-none p-0 text-[0.8125rem] text-[#4b5563]">
      <li>
        <span class="mr-[0.35rem] inline-block h-[1.1rem] min-w-[1.1rem] rounded-full bg-[#b45309] text-center align-middle text-[0.7rem] leading-[1.1rem] text-white">N</span>
        Pedidos pendientes de autorización
      </li>
      <li>
        <span class="mr-[0.35rem] inline-block h-[1.1rem] min-w-[1.1rem] rounded-sm border border-dashed border-[#6b7280] text-center align-middle text-[0.7rem] leading-[1.1rem]"></span>
        Día anterior (solo lectura)
      </li>
      <li>Los días sin pedidos no se pueden elegir.</li>
    </ul>
  </section>
</template>
