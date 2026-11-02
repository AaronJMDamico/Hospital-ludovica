<script setup>
import { ref } from 'vue'
import { http } from '@/services/httpClient'

const cargando = ref(false)
const configuracion = ref(null)
const error = ref(null)

/** Consulta la configuración del sistema usando el cliente HTTP compartido. */
async function consultarConfiguracion() {
  cargando.value = true
  configuracion.value = null
  error.value = null

  try {
    configuracion.value = await http.get('configuration', undefined, { auth: false })
  } catch (fallo) {
    error.value = {
      status: fallo.status ?? 'sin estado HTTP',
      tipo: fallo.tipo ?? 'desconocido',
      mensaje: fallo.mensaje ?? fallo.message ?? 'Ocurrió un error inesperado.',
    }
  } finally {
    cargando.value = false
  }
}
</script>

<template>
  <main class="pagina-prueba">
    <section class="panel" aria-labelledby="titulo-prueba">
      <p class="etiqueta">Diagnóstico del portal</p>
      <h1 id="titulo-prueba">Prueba del cliente HTTP</h1>
      <p>
        Esta vista consulta <code>GET /api/configuration</code> mediante el cliente HTTP compartido.
      </p>

      <button type="button" :disabled="cargando" @click="consultarConfiguracion">
        {{ cargando ? 'Consultando…' : 'Consultar configuración' }}
      </button>

      <p v-if="cargando" class="estado" role="status">Esperando respuesta de la API…</p>

      <section v-if="configuracion !== null" class="resultado correcto" aria-live="polite">
        <h2>Respuesta recibida</h2>
        <pre>{{ JSON.stringify(configuracion, null, 2) }}</pre>
      </section>

      <section v-if="error" class="resultado fallido" role="alert">
        <h2>Error normalizado</h2>
        <dl>
          <dt>Estado</dt>
          <dd>{{ error.status }}</dd>
          <dt>Tipo</dt>
          <dd>{{ error.tipo }}</dd>
          <dt>Mensaje</dt>
          <dd>{{ error.mensaje }}</dd>
        </dl>
      </section>
    </section>
  </main>
</template>

<style scoped>
.pagina-prueba {
  min-height: 100vh;
  padding: 2rem 1rem;
  background: #f3f4f6;
  color: #1f2937;
  font-family: Arial, sans-serif;
}

.panel {
  width: min(100%, 48rem);
  margin: 0 auto;
  padding: 2rem;
  border-radius: 0.75rem;
  background: #fff;
  box-shadow: 0 10px 25px rgb(15 23 42 / 10%);
}

.etiqueta {
  margin: 0 0 0.5rem;
  color: #4b5563;
  font-size: 0.875rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

h1 {
  margin: 0;
  font-size: clamp(1.5rem, 5vw, 2rem);
}

button {
  min-height: 2.75rem;
  margin-top: 0.75rem;
  padding: 0.65rem 1rem;
  border: 0;
  border-radius: 0.375rem;
  background: #1d4ed8;
  color: #fff;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

button:disabled {
  cursor: wait;
  opacity: 0.65;
}

.estado {
  margin-top: 1rem;
}

.resultado {
  margin-top: 1.5rem;
  padding: 1rem;
  border-radius: 0.5rem;
}

.resultado h2 {
  margin: 0 0 0.75rem;
  font-size: 1.125rem;
}

.correcto {
  background: #ecfdf5;
  color: #065f46;
}

.fallido {
  background: #fef2f2;
  color: #991b1b;
}

pre {
  overflow-x: auto;
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

dl {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.5rem 1rem;
  margin: 0;
}

dt {
  font-weight: 700;
}

dd {
  margin: 0;
  overflow-wrap: anywhere;
}
</style>
