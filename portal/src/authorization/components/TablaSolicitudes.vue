<script setup>
/**
 * VISTA pura: detalle nominado (persona + comida + menú + condición) con la
 * decisión de cada solicitud. No decide nada: emite `alternar` al controlador.
 */
import { etiquetaCondicion } from '../utils/autorizacion'

defineProps({
  solicitudes: { type: Array, required: true },
  decisiones: { type: Object, required: true },
  editable: { type: Boolean, default: false },
  deshabilitado: { type: Boolean, default: false }, // hay una solicitud en curso
  pendiente: { type: Boolean, default: false }, // pedido sin resolver (para solo lectura)
})
defineEmits(['alternar'])

// Condición y decisión se comunican con texto + símbolo + color a la vez, para
// que se distingan aunque no se perciban los colores (criterio de accesibilidad).
const CLASE_CONDICION = {
  Regular: 'bg-[#dcfce7] text-[#14532d]',
  Excepcion: 'bg-[#fef3c7] text-[#78350f]',
}
const SIMBOLO_CONDICION = { Regular: '●', Excepcion: '▲' }
const CELDA = 'border-b border-[#e5e7eb] px-2 py-1.5 text-left'
</script>

<template>
  <div class="overflow-x-auto rounded-xl bg-white shadow-[0_2px_8px_rgb(15_23_42/8%)]">
    <table class="w-full border-collapse text-[0.9375rem]">
      <caption class="sr-only">Solicitudes del pedido por persona y comida</caption>
      <thead>
        <tr>
          <th scope="col" :class="CELDA">Persona</th>
          <th scope="col" :class="CELDA">DNI</th>
          <th scope="col" :class="CELDA">Comida</th>
          <th scope="col" :class="CELDA">Menú</th>
          <th scope="col" :class="CELDA">Condición</th>
          <th scope="col" :class="CELDA">Decisión</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="s in solicitudes" :key="s.detalle_id">
          <th scope="row" :class="[CELDA, 'font-semibold']">{{ s.persona.apellido }}, {{ s.persona.nombre }}</th>
          <td :class="CELDA">{{ s.persona.dni }}</td>
          <td :class="CELDA">{{ s.tipo_comida }}</td>
          <td :class="CELDA">{{ s.tipo_menu }}</td>
          <td :class="CELDA">
            <span
              class="inline-block rounded-full px-2.5 py-1 text-[0.8125rem] font-bold"
              :class="CLASE_CONDICION[s.condicion] ?? 'bg-[#e5e7eb] text-[#374151]'"
            >
              <span aria-hidden="true">{{ SIMBOLO_CONDICION[s.condicion] ?? '—' }}</span>
              {{ etiquetaCondicion(s.condicion) }}
            </span>
          </td>
          <td :class="CELDA">
            <!-- Editable: checkbox con área táctil de 44px y etiqueta propia. -->
            <label v-if="editable" class="flex min-h-11 min-w-11 cursor-pointer items-center gap-2 font-bold">
              <input
                type="checkbox"
                class="size-6 cursor-pointer"
                :checked="decisiones[s.detalle_id]"
                :disabled="deshabilitado"
                :aria-label="`Autorizar ${s.tipo_comida} de ${s.persona.apellido}, ${s.persona.nombre}`"
                @change="$emit('alternar', s.detalle_id)"
              />
              <span :class="decisiones[s.detalle_id] ? 'text-[#14532d]' : 'text-[#7f1d1d]'">
                {{ decisiones[s.detalle_id] ? '✔ Autorizada' : '✖ No autorizada' }}
              </span>
            </label>
            <!-- Solo lectura: se muestra lo que guardó el servidor. -->
            <span v-else-if="pendiente" class="font-bold text-[#78350f]">⏳ Sin resolver</span>
            <span v-else class="font-bold" :class="decisiones[s.detalle_id] ? 'text-[#14532d]' : 'text-[#7f1d1d]'">
              {{ decisiones[s.detalle_id] ? '✔ Autorizada' : '✖ No autorizada' }}
            </span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
