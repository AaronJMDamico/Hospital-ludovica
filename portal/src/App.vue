<script setup>
import { RouterView } from 'vue-router'
import ApiErrorNotice from './components/ui/ApiErrorNotice.vue'
import LoadingSpinner from './components/ui/LoadingSpinner.vue'
import { useConfigurationStore } from './stores/configuration'
import MaintenanceView from './views/MaintenanceView.vue'

const configurationStore = useConfigurationStore()
</script>

<template>
  <main
    v-if="configurationStore.cargando"
    class="inicio-portal inicio-portal--cargando"
    aria-live="polite"
  >
    <LoadingSpinner etiqueta="Cargando la configuración del sistema…" />
  </main>

  <MaintenanceView
    v-else-if="configurationStore.sitioEnMantenimiento"
    :mensaje="configurationStore.mensajeMantenimiento"
    :consultas-realizadas="configurationStore.consultasMantenimiento"
    :accion-reintentar="configurationStore.verificarEstadoMantenimiento"
  />

  <main v-else-if="configurationStore.error" class="inicio-portal">
    <ApiErrorNotice
      :error="configurationStore.error"
      :accion-reintentar="configurationStore.cargarConfiguracion"
      siempre-reintentar
    />
  </main>

  <RouterView v-else />
</template>

<style scoped>
.inicio-portal {
  display: grid;
  min-height: 100vh;
  place-content: center;
  padding: 1.5rem;
}

.inicio-portal--cargando {
  background: #292929;
  color: #f5f5f5;
}

.inicio-portal--cargando :deep(.carga) {
  color: inherit;
}
</style>
