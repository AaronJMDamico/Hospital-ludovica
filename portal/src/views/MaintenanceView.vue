<script setup>
import { ref } from 'vue'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import AsyncButton from '@/components/buttons/AsyncButton.vue'

/** Presenta el aviso público mientras el portal está en mantenimiento. */
const props = defineProps({
  mensaje: { type: String, default: '' },
  consultasRealizadas: { type: Number, default: 0 },
  accionReintentar: { type: Function, required: true },
})

const errorReintento = ref(null)

/** Limpia el error anterior antes de volver a consultar el estado. */
async function reintentar() {
  errorReintento.value = null
  return props.accionReintentar()
}

/** Guarda el error recibido al consultar nuevamente el estado del sitio. */
function registrarError(error) {
  errorReintento.value = error
}
</script>

<template>
  <main class="pantalla-mantenimiento" aria-labelledby="titulo-mantenimiento">
    <section class="aviso-mantenimiento" role="status">
      <p class="etiqueta">Servicio temporalmente no disponible</p>
      <h1 id="titulo-mantenimiento">Estamos realizando tareas de mantenimiento</h1>
      <p class="mensaje">
        {{ mensaje || 'El sitio se encuentra en mantenimiento. Intente nuevamente más tarde.' }}
      </p>
      <p class="contador-consultas" aria-live="polite">
        Consultas de verificación desde esta pantalla: {{ consultasRealizadas }}
      </p>
      <BaseAlert
        v-if="errorReintento"
        class="error-reintento"
        variant="error"
        title="No se pudo consultar el estado"
      >
        <p>{{ errorReintento.mensaje || 'Revisá tu conexión e intentá nuevamente.' }}</p>
      </BaseAlert>
      <AsyncButton
        class="boton-reintentar"
        variante="secundario"
        texto-carga="Consultando…"
        :accion="reintentar"
        @error="registrarError"
      >
        Volver a intentar
      </AsyncButton>
    </section>
  </main>
</template>

<style scoped>
.pantalla-mantenimiento {
  display: grid;
  min-height: 100vh;
  place-items: center;
  padding: 1.5rem;
  background: #f3f4f6;
  color: #1f2937;
}

.aviso-mantenimiento {
  width: min(100%, 42rem);
  padding: 2.5rem 2rem;
  border-radius: 0.75rem;
  background: #fff;
  box-shadow: 0 10px 25px rgb(15 23 42 / 10%);
  text-align: center;
}

.etiqueta {
  margin: 0 0 0.75rem;
  color: #4b5563;
  font-size: 0.875rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

h1 {
  margin: 0;
  font-size: clamp(1.75rem, 5vw, 2.25rem);
}

.mensaje {
  margin: 1rem 0 0;
  line-height: 1.6;
  white-space: pre-line;
}

.contador-consultas {
  margin: 1rem 0 0;
  color: #4b5563;
  font-size: 0.875rem;
}

.error-reintento,
.boton-reintentar {
  margin-top: 1.25rem;
}
</style>
