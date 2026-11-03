<script setup>
import { computed } from 'vue'
import AppMessage from './AppMessage.vue'
import AsyncButton from './AsyncButton.vue'

/** Presenta errores HTTP comunes y permite reintentar fallos transitorios. */
const props = defineProps({
  error: { type: Object, default: null },
  accionReintentar: { type: Function, default: null },
  siempreReintentar: { type: Boolean, default: false },
})

const emit = defineEmits(['reintentar'])
const tipoMensaje = computed(() => (props.error?.status === 403 ? 'advertencia' : 'error'))
const titulo = computed(() => {
  const titulos = {
    400: 'Revisá los datos ingresados',
    403: 'Acceso denegado',
    404: 'No se encontró el recurso',
    409: 'No se pudo completar por un conflicto',
    500: 'Error del servidor',
    0: 'Problema de conexión',
  }
  return titulos[props.error?.status] ?? 'No se pudo completar la operación'
})

/** Ejecuta el reintento proporcionado por la vista. */
function reintentar() {
  emit('reintentar')
  return props.accionReintentar?.()
}
</script>

<template>
  <AppMessage v-if="error" :tipo="tipoMensaje" :titulo="titulo" role="alert">
    <p>{{ error.mensaje || 'Ocurrió un error inesperado.' }}</p>
    <AsyncButton
      v-if="(error.reintentable || siempreReintentar) && accionReintentar"
      class="accion-reintentar"
      variante="secundario"
      texto-carga="Reintentando…"
      :accion="reintentar"
    >
      Reintentar
    </AsyncButton>
  </AppMessage>
</template>

<style scoped>
p { margin: 0; }
.accion-reintentar { margin-top: 0.75rem; }
</style>
