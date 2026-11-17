<script setup>
/**
 * Los 5 filtros operativos. No modifica sus props: emite el objeto de filtros
 * actualizado y el padre decide qué hacer.
 */
import { computed } from 'vue'

const props = defineProps({
  modelValue: { type: Object, required: true },
  sectores: { type: Array, default: () => [] },
  tiposComida: { type: Array, default: () => [] },
  tiposMenu: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:modelValue', 'limpiar'])

// Cada cadena va completa para que Tailwind detecte las clases.
const CLASE_SELECT =
  'min-h-11 rounded-lg border border-[#6b7280] bg-white px-2 text-[1rem] focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#93c5fd]'
const CLASE_LIMPIAR =
  'min-h-11 cursor-pointer rounded-lg border border-[#1d4ed8] bg-white font-bold text-[#1d4ed8] focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#93c5fd] disabled:cursor-not-allowed disabled:border-[#d1d5db] disabled:text-[#9ca3af]'

const aOpciones = (lista) => lista.map((x) => ({ valor: String(x.id), texto: x.nombre }))

// Una sola definición por filtro: el template recorre la lista y no repite markup.
const campos = computed(() => [
  { clave: 'sector_id', etiqueta: 'Sector', todos: 'Todos', opciones: aOpciones(props.sectores) },
  { clave: 'tipo_comida_id', etiqueta: 'Tipo de comida', todos: 'Todas', opciones: aOpciones(props.tiposComida) },
  { clave: 'tipo_menu_id', etiqueta: 'Tipo de menú', todos: 'Todos', opciones: aOpciones(props.tiposMenu) },
  {
    clave: 'condicion', etiqueta: 'Condición', todos: 'Todas',
    opciones: [{ valor: 'regular', texto: 'Regular' }, { valor: 'excepcion', texto: 'Excepción' }],
  },
  {
    clave: 'estado', etiqueta: 'Estado', todos: 'Todos',
    opciones: [
      { valor: 'confirmado', texto: 'Confirmado (pendiente de autorización)' },
      { valor: 'autorizado', texto: 'Autorizado' },
      { valor: 'rechazado', texto: 'Rechazado' },
    ],
  },
])

const activos = computed(() => Object.values(props.modelValue).filter(Boolean).length)

function cambiar(clave, valor) {
  emit('update:modelValue', { ...props.modelValue, [clave]: valor })
}
</script>

<template>
  <form
    class="grid gap-3 rounded-xl bg-white p-4 shadow-[0_2px_8px_rgb(15_23_42/8%)]"
    aria-label="Filtros de pedidos"
    @submit.prevent
  >
    <div v-for="campo in campos" :key="campo.clave" class="grid gap-1">
      <label :for="`filtro-${campo.clave}`" class="text-[0.875rem] font-bold text-[#1f2937]">{{ campo.etiqueta }}</label>
      <select
        :id="`filtro-${campo.clave}`"
        :class="CLASE_SELECT"
        :value="modelValue[campo.clave]"
        @change="cambiar(campo.clave, $event.target.value)"
      >
        <option value="">{{ campo.todos }}</option>
        <option v-for="op in campo.opciones" :key="op.valor" :value="op.valor">{{ op.texto }}</option>
      </select>
    </div>
    <button type="button" :class="CLASE_LIMPIAR" :disabled="activos === 0" @click="$emit('limpiar')">
      Limpiar filtros<span v-if="activos"> ({{ activos }})</span>
    </button>
  </form>
</template>
