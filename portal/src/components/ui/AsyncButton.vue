<script setup>
import { ref } from 'vue'

/** Ejecuta una acción asíncrona y bloquea el botón hasta que termine. */
const props = defineProps({
  accion: { type: Function, required: true },
  textoCarga: { type: String, default: 'Procesando…' },
  variante: { type: String, default: 'primario', validator: (valor) => ['primario', 'peligro', 'secundario'].includes(valor) },
  tipo: { type: String, default: 'button', validator: (valor) => ['button', 'submit'].includes(valor) },
})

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
  <button :type="tipo" :class="`boton--${variante}`" :disabled="cargando" :aria-busy="cargando" @click="ejecutar">
    <span v-if="cargando" class="boton__rueda" aria-hidden="true" />
    <slot :cargando="cargando">{{ cargando ? textoCarga : 'Continuar' }}</slot>
  </button>
</template>

<style scoped>
button { display: inline-flex; min-height: 2.75rem; align-items: center; justify-content: center; gap: 0.55rem; padding: 0.65rem 1rem; border: 0; border-radius: 0.375rem; color: white; font: inherit; font-weight: 700; cursor: pointer; }
button:disabled { cursor: wait; opacity: 0.65; }
button:focus-visible { outline: 3px solid #93c5fd; outline-offset: 2px; }
.boton--primario { background: #1d4ed8; }
.boton--peligro { background: #b91c1c; }
.boton--secundario { color: #374151; background: #e5e7eb; }
.boton__rueda { width: 1rem; height: 1rem; border: 2px solid rgb(255 255 255 / 45%); border-top-color: currentColor; border-radius: 50%; animation: girar 0.75s linear infinite; }
@keyframes girar { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .boton__rueda { animation-duration: 1.8s; } }
</style>
