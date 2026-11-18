<script setup>
import { computed } from 'vue'
import BaseAlert from './BaseAlert.vue'
import AsyncButton from '../buttons/AsyncButton.vue'

/** Presenta errores HTTP comunes y permite reintentar fallos transitorios. */
const props = defineProps({
  error: { type: Object, default: null },
  accionReintentar: { type: Function, default: null },
  siempreReintentar: { type: Boolean, default: false },
  tituloConflicto: { type: String, default: 'No se pudo completar por un conflicto' },
})

const emit = defineEmits(['reintentar'])
const varianteMensaje = computed(() => (props.error?.status === 403 ? 'warning' : 'error'))
const titulo = computed(() => {
  const titulos = {
    400: 'Revisá los datos ingresados',
    403: 'Acceso denegado',
    404: 'No se encontró el recurso',
    409: props.tituloConflicto,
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
  <BaseAlert v-if="error" :variant="varianteMensaje" :title="titulo" role="alert">
    <p class="m-0">{{ error.message || error.mensaje || 'Ocurrió un error inesperado.' }}</p>
    <AsyncButton
      v-if="(error.reintentable || siempreReintentar) && accionReintentar"
      class="mt-3"
      variante="secundario"
      texto-carga="Reintentando…"
      :accion="reintentar"
    >
      Reintentar
    </AsyncButton>
  </BaseAlert>
</template>
