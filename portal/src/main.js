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

router.afterEach(() => {
  authStore.sincronizarDesdeStorage()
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
  onUnavailable: async () => {
    try {
      await configurationStore.actualizarConfiguracion()
    } catch {
      // Si no se puede consultar la configuración, se conserva la pantalla actual.
    }
  },
})

// Inicia la carga antes del montaje para que App muestre su estado de espera.
void configurationStore.cargarConfiguracion().catch(() => {})

app.mount('#app')
