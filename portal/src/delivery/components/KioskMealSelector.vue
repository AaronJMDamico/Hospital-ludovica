<script setup>
/**
 * Barra táctil de selección del turno de comida en el Modo Kiosco.
 *
 * Muestra las cuatro comidas (Desayuno, Almuerzo, Merienda y Cena) con sus horarios
 * configurados, destaca visualmente la que corresponde a la hora actual y permite
 * cambiarla manualmente con un toque.
 */
defineProps({
  /** Lista de comidas con ``{ id, clave, nombre, inicio, fin }``. */
  comidas: {
    type: Array,
    required: true,
  },
  /** Identificador del tipo de comida actualmente seleccionado. */
  comidaSeleccionadaId: {
    type: Number,
    required: true,
  },
  /** Identificador de la comida detectada automáticamente por horario. */
  comidaAutomaticaId: {
    type: Number,
    default: null,
  },
  /** Indica si la comida automática se encuentra estrictamente dentro del rango horario actual. */
  enHorarioActivo: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['seleccionar', 'restaurar-horario'])
</script>

<template>
  <section class="flex flex-col gap-2" aria-label="Selección del turno de comida">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-xs font-extrabold uppercase tracking-wider text-slate-700">
          Turno de entrega
        </span>
        <span
          v-if="comidaSeleccionadaId !== comidaAutomaticaId"
          class="inline-flex items-center rounded-full border border-amber-300 bg-amber-100 px-2.5 py-0.5 text-xs font-bold text-amber-800"
        >
          Selección manual activa
        </span>
      </div>

      <button
        v-if="comidaSeleccionadaId !== comidaAutomaticaId"
        type="button"
        class="min-h-12 cursor-pointer rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-bold text-blue-700 transition-colors hover:bg-blue-50 focus:ring-4 focus:ring-blue-200 focus:outline-none"
        @click="emit('restaurar-horario')"
      >
        Volver al turno por horario
      </button>
    </div>

    <div
      class="grid grid-cols-2 gap-2.5 md:grid-cols-4"
      role="radiogroup"
      aria-label="Comidas del día"
    >
      <button
        v-for="comida in comidas"
        :key="comida.id"
        type="button"
        role="radio"
        :aria-checked="comida.id === comidaSeleccionadaId"
        class="flex min-h-14 cursor-pointer flex-col items-start justify-center gap-1 rounded-xl border-2 px-3.5 py-2.5 text-left transition-all focus:ring-4 focus:ring-blue-200 focus:outline-none active:scale-[0.99]"
        :class="
          comida.id === comidaSeleccionadaId
            ? 'border-emerald-700 bg-emerald-700 text-white shadow-sm'
            : comida.id === comidaAutomaticaId
              ? 'border-blue-300 bg-slate-50 text-slate-800 hover:bg-slate-100'
              : 'border-slate-300 bg-white text-slate-800 hover:bg-slate-50'
        "
        @click="emit('seleccionar', comida.id)"
      >
        <div class="flex w-full items-center justify-between gap-2">
          <span class="text-base font-extrabold">{{ comida.nombre }}</span>
          <span
            v-if="comida.id === comidaAutomaticaId"
            class="inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-extrabold uppercase tracking-wide"
            :class="
              comida.id === comidaSeleccionadaId
                ? 'bg-white/25 text-white'
                : 'bg-blue-100 text-blue-800'
            "
          >
            {{ enHorarioActivo ? 'En curso' : 'Sugerido' }}
          </span>
        </div>
        <span
          class="text-xs font-semibold"
          :class="comida.id === comidaSeleccionadaId ? 'text-emerald-50' : 'text-slate-600'"
        >
          {{ comida.inicio }} a {{ comida.fin }} hs
        </span>
      </button>
    </div>
  </section>
</template>
