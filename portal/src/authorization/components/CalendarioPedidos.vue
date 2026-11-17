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
  <section class="calendario" aria-labelledby="calendario-titulo" :aria-busy="cargando">
    <header class="calendario__cabecera">
      <button type="button" class="calendario__nav" aria-label="Mes anterior" @click="$emit('cambiar-mes', -1)">‹</button>
      <h2 id="calendario-titulo" aria-live="polite">{{ tituloMes }}</h2>
      <button type="button" class="calendario__nav" aria-label="Mes siguiente" @click="$emit('cambiar-mes', 1)">›</button>
    </header>
    <p v-if="cargando" class="calendario__cargando" role="status">Actualizando calendario…</p>
    <div class="calendario__grilla">
      <span v-for="d in DIAS_SEMANA" :key="d" class="calendario__dia-semana" aria-hidden="true">{{ d }}</span>
      <!-- Los días sin pedidos están deshabilitados: solo se navega entre fechas con datos. -->
      <button
        v-for="dia in dias"
        :key="dia.iso"
        type="button"
        class="dia"
        :class="{
          'dia--otro-mes': !dia.delMes,
          'dia--hoy': dia.iso === hoy,
          'dia--elegido': dia.iso === seleccionada,
          'dia--semana': dia.enSemana,
          'dia--pendiente': dia.info?.pendientes > 0,
          'dia--lectura': dia.info?.solo_lectura,
        }"
        :disabled="!dia.info"
        :aria-pressed="dia.iso === seleccionada"
        :aria-label="etiqueta(dia)"
        @click="$emit('seleccionar', dia.iso)"
      >
        <span>{{ dia.numero }}</span>
        <!-- El número de pendientes se muestra como texto, no solo con color. -->
        <span v-if="dia.info?.pendientes" class="dia__pendientes" aria-hidden="true">{{ dia.info.pendientes }}</span>
      </button>
    </div>

    <ul class="calendario__leyenda">
      <li><span class="leyenda leyenda--pendiente">N</span> Pedidos pendientes de autorización</li>
      <li><span class="leyenda leyenda--lectura"></span> Día anterior (solo lectura)</li>
      <li>Los días sin pedidos no se pueden elegir.</li>
    </ul>
  </section>
</template>

<style scoped>
.calendario { background: #fff; border-radius: 0.75rem; padding: 1rem; box-shadow: 0 2px 8px rgb(15 23 42 / 8%); }
.calendario__cabecera { display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.75rem; }
.calendario__cabecera h2 { margin: 0; font-size: 1.125rem; }
.calendario__nav { min-width: 2.75rem; min-height: 2.75rem; border: 1px solid #9ca3af; border-radius: 0.5rem; background: #fff; font-size: 1.25rem; cursor: pointer; }
.calendario__cargando { margin: 0 0 0.5rem; font-size: 0.875rem; color: #1e3a8a; }
.calendario__grilla { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 0.25rem; }
.calendario__dia-semana { text-align: center; font-size: 0.75rem; font-weight: 700; color: #4b5563; }
.dia { position: relative; min-height: 2.75rem; border: 1px solid transparent; border-radius: 0.5rem; background: #eff6ff; color: #1e3a8a; font-weight: 700; cursor: pointer; }
.dia:disabled { background: transparent; color: #9ca3af; font-weight: 400; cursor: not-allowed; }
.dia--otro-mes { opacity: 0.6; }
.dia--semana { background: #dbeafe; }
.dia--lectura { border: 1px dashed #6b7280; }
.dia--hoy { border-color: #1d4ed8; box-shadow: inset 0 0 0 1px #1d4ed8; }
.dia--elegido { background: #1d4ed8; color: #fff; }
.dia__pendientes { position: absolute; top: 1px; right: 2px; min-width: 1.1rem; padding: 0 0.2rem; border-radius: 999px; background: #b45309; color: #fff; font-size: 0.7rem; line-height: 1.1rem; }
.dia:focus-visible, .calendario__nav:focus-visible { outline: 3px solid #93c5fd; outline-offset: 2px; }
.calendario__leyenda { margin: 0.75rem 0 0; padding: 0; list-style: none; font-size: 0.8125rem; color: #4b5563; }
.leyenda { display: inline-block; min-width: 1.1rem; height: 1.1rem; margin-right: 0.35rem; border-radius: 999px; text-align: center; font-size: 0.7rem; line-height: 1.1rem; vertical-align: middle; }
.leyenda--pendiente { background: #b45309; color: #fff; }
.leyenda--lectura { border: 1px dashed #6b7280; border-radius: 0.25rem; }
</style>
