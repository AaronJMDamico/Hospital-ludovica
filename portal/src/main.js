import './assets/main.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { setApiHandlers } from './services/httpClient'
import { useAuthStore } from './stores/auth'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)

const authStore = useAuthStore(pinia)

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
})

app.mount('#app')
