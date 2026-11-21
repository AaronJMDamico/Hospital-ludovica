<script setup>
/** Barra de filtros reutilizable del módulo de reportes. */
const props = defineProps({
  modelValue: { type: Object, required: true },
  sectores: { type: Array, default: () => [] },
  tiposComida: { type: Array, default: () => [] },
  tiposMenu: { type: Array, default: () => [] },
  cargando: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'submit'])

/** Actualiza un único filtro sin mutar el objeto recibido por props.
 *
 * @param {string} clave Campo del filtro que cambia.
 * @param {string} valor Nuevo valor seleccionado.
 * @returns {void}
 */
function actualizar(clave, valor) {
  emit('update:modelValue', { ...props.modelValue, [clave]: valor })
}
</script>

<template>
  <form
    class="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
    @submit.prevent="$emit('submit')"
  >
    <label class="text-sm font-medium text-slate-900">
      Desde
      <input
        :value="modelValue.fechaInicio"
        class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"
        type="date"
        required
        @input="actualizar('fechaInicio', $event.target.value)"
      >
    </label>
    <label class="text-sm font-medium text-slate-900">
      Hasta
      <input
        :value="modelValue.fechaFin"
        class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm"
        type="date"
        required
        @input="actualizar('fechaFin', $event.target.value)"
      >
    </label>
    <label class="text-sm font-medium text-slate-900">
      Sector
      <select :value="modelValue.sector" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" @change="actualizar('sector', $event.target.value)">
        <option value="">Todos</option>
        <option v-for="sector in sectores" :key="sector.id" :value="String(sector.id)">{{ sector.nombre }}</option>
      </select>
    </label>
    <label class="text-sm font-medium text-slate-900">
      Comida
      <select :value="modelValue.comida" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" @change="actualizar('comida', $event.target.value)">
        <option value="">Todas</option>
        <option v-for="comida in tiposComida" :key="comida.id" :value="String(comida.id)">{{ comida.nombre }}</option>
      </select>
    </label>
    <label class="text-sm font-medium text-slate-900">
      Menú
      <select :value="modelValue.menu" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" @change="actualizar('menu', $event.target.value)">
        <option value="">Todos</option>
        <option v-for="menu in tiposMenu" :key="menu.id" :value="String(menu.id)">{{ menu.nombre }}</option>
      </select>
    </label>
    <label class="text-sm font-medium text-slate-900">
      Estado
      <select :value="modelValue.estado" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" @change="actualizar('estado', $event.target.value)">
        <option value="">Todos</option>
        <option value="Confirmado">Confirmado</option>
        <option value="Autorizado">Autorizado</option>
        <option value="Rechazado">Rechazado</option>
      </select>
    </label>
    <label class="text-sm font-medium text-slate-900">
      Condición
      <select :value="modelValue.condicion" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" @change="actualizar('condicion', $event.target.value)">
        <option value="todas">Todas</option>
        <option value="regular">Regular</option>
        <option value="excepcion">Excepción</option>
      </select>
    </label>
    <label class="text-sm font-medium text-slate-900">
      Agrupar evolución
      <select :value="modelValue.periodo" class="mt-1.5 min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" @change="actualizar('periodo', $event.target.value)">
        <option value="dia">Día</option>
        <option value="semana">Semana</option>
        <option value="mes">Mes</option>
      </select>
    </label>
    <button
      class="min-h-11 cursor-pointer rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60 md:col-span-2 lg:col-span-3 xl:col-span-6"
      type="submit"
      :disabled="cargando"
    >
      {{ cargando ? 'Consultando…' : 'Aplicar filtros' }}
    </button>
  </form>
</template>
