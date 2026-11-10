<script setup>
import { RouterView } from 'vue-router'
import ApiErrorNotice from './components/alert/ApiErrorNotice.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import { useConfigurationStore } from './stores/configuration'
import MaintenanceView from './views/MaintenanceView.vue'

const configurationStore = useConfigurationStore()
</script>

<template>
  <main
    v-if="configurationStore.cargando"
    class="grid min-h-dvh place-content-center bg-slate-50 p-6 text-slate-700"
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

  <main
    v-else-if="configurationStore.error"
    class="grid min-h-dvh place-content-center bg-slate-50 p-6 text-slate-700"
  >
    <ApiErrorNotice
      :error="configurationStore.error"
      :accion-reintentar="configurationStore.cargarConfiguracion"
      siempre-reintentar
    />
  </main>

  <RouterView v-else />
</template>
