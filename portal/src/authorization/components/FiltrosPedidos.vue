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
  <form class="filtros" aria-label="Filtros de pedidos" @submit.prevent>
    <div v-for="campo in campos" :key="campo.clave" class="filtros__campo">
      <label :for="`filtro-${campo.clave}`">{{ campo.etiqueta }}</label>
      <select
        :id="`filtro-${campo.clave}`"
        :value="modelValue[campo.clave]"
        @change="cambiar(campo.clave, $event.target.value)"
      >
        <option value="">{{ campo.todos }}</option>
        <option v-for="op in campo.opciones" :key="op.valor" :value="op.valor">{{ op.texto }}</option>
      </select>
    </div>
    <button type="button" class="filtros__limpiar" :disabled="activos === 0" @click="$emit('limpiar')">
      Limpiar filtros<span v-if="activos"> ({{ activos }})</span>
    </button>
  </form>
</template>

<style scoped>
.filtros { display: grid; gap: 0.75rem; background: #fff; border-radius: 0.75rem; padding: 1rem; box-shadow: 0 2px 8px rgb(15 23 42 / 8%); }
.filtros__campo { display: grid; gap: 0.25rem; }
label { font-size: 0.875rem; font-weight: 700; color: #1f2937; }
select { min-height: 2.75rem; padding: 0 0.5rem; border: 1px solid #6b7280; border-radius: 0.5rem; background: #fff; font-size: 1rem; }
.filtros__limpiar { min-height: 2.75rem; border: 1px solid #1d4ed8; border-radius: 0.5rem; background: #fff; color: #1d4ed8; font-weight: 700; cursor: pointer; }
.filtros__limpiar:disabled { border-color: #d1d5db; color: #9ca3af; cursor: not-allowed; }
select:focus-visible, .filtros__limpiar:focus-visible { outline: 3px solid #93c5fd; outline-offset: 2px; }
</style>
