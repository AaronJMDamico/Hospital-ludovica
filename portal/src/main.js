import './assets/main.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { setApiHandlers } from './services/httpClient'
import { limpiarSesion } from './services/tokenStorage'

setApiHandlers({
  onUnauthorized: () => {
    limpiarSesion()
    const rutaActual = router.currentRoute.value
    if (rutaActual.name !== 'login') {
      void router.replace({
        name: 'login',
        query: { redirect: rutaActual.fullPath },
      })
    }
  },
})

const app = createApp(App)

app.use(createPinia())
app.use(router)

app.mount('#app')
