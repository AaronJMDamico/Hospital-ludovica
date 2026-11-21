import './assets/main.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { setApiHandlers } from './services/httpClient'
import { useAuthStore } from './stores/auth'
import { useConfigurationStore } from './stores/configuration'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)

const authStore = useAuthStore(pinia)
const configurationStore = useConfigurationStore(pinia)

const TITULO_BASE = 'Hospital Sor María Ludovica'

router.afterEach((to) => {
  authStore.sincronizarDesdeStorage()
  document.title = to.meta?.titulo
    ? `${to.meta.titulo} | ${TITULO_BASE}`
    : `Portal operativo | ${TITULO_BASE}`
})

setApiHandlers({
  onUnauthorized: () => {
    authStore.limpiarSesionLocal()
    const rutaActual = router.currentRoute.value
    if (rutaActual.name !== 'login') {
      void router.replace({
        name: 'login',
        query: { redirect: rutaActual.fullPath },
      })
    }
  },
  onUnavailable: (error) => {
    configurationStore.activarMantenimiento(error.mensaje)
  },
})

// Inicia la carga antes del montaje para que App muestre su estado de espera.
void configurationStore.cargarConfiguracion().catch(() => {})

app.mount('#app')
