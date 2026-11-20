<script setup>
import { ref } from 'vue'

/** Ejecuta una acción asíncrona y bloquea el botón hasta que termine. */
const props = defineProps({
  accion: { type: Function, required: true },
  textoCarga: { type: String, default: 'Procesando…' },
  variante: {
    type: String,
    default: 'primario',
    validator: (valor) => ['primario', 'peligro', 'secundario'].includes(valor),
  },
  tipo: {
    type: String,
    default: 'button',
    validator: (valor) => ['button', 'submit'].includes(valor),
  },
})

const CLASES_VARIANTE = {
  primario: 'bg-blue-700 text-white hover:bg-blue-800',
  peligro: 'bg-red-700 text-white hover:bg-red-800',
  secundario: 'bg-gray-200 text-gray-700 hover:bg-gray-300',
}

const emit = defineEmits(['error'])
const cargando = ref(false)

/** Invoca la acción y evita ejecuciones simultáneas. */
async function ejecutar() {
  if (cargando.value) return
  cargando.value = true
  try {
    await props.accion()
  } catch (error) {
    emit('error', error)
  } finally {
    cargando.value = false
  }
}

defineExpose({ ejecutar })
</script>

<template>
  <button
    :type="tipo"
    class="inline-flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-md border-0 px-4 py-2.5 font-bold transition-colors focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-300 disabled:cursor-not-allowed disabled:opacity-65"
    :class="CLASES_VARIANTE[variante] ?? CLASES_VARIANTE.primario"
    :disabled="cargando"
    :aria-busy="cargando"
    @click="ejecutar"
  >
    <span
      v-if="cargando"
      class="size-4 animate-spin rounded-full border-2 border-white/45 border-t-current"
      aria-hidden="true"
    />
    <slot :cargando="cargando">{{ cargando ? textoCarga : 'Continuar' }}</slot>
  </button>
</template>
