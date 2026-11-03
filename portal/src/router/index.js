import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import AccessDeniedView from '../views/AccessDeniedView.vue'
import LoginView from '../views/LoginView.vue'
import AppLayout from '../layouts/AppLayout.vue'
import KioskLayout from '../layouts/KioskLayout.vue'
import { getToken, getUsuario } from '../services/tokenStorage'

/** Roles operativos que pueden utilizar el portal. */
export const roles = {
  jefeServicio: 'Jefe de Servicio',
  servicioAlimentacion: 'Servicio de Alimentacion',
  sectorComedor: 'Sector Comedor',
}

const rolesOperativos = Object.values(roles)

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { public: true },
    },
    {
      path: '/',
      component: AppLayout,
      children: [
        {
          path: '',
          name: 'home',
          component: HomeView,
          meta: {
            roles: [roles.jefeServicio, roles.servicioAlimentacion],
            menu: { label: 'Inicio', orden: 1 },
          },
        },
        {
          path: 'about',
          name: 'about',
          component: () => import('../views/AboutView.vue'),
          meta: {
            roles: [roles.jefeServicio, roles.servicioAlimentacion],
            menu: { label: 'Acerca de', orden: 2 },
          },
        },
      ],
    },
    {
      path: '/entrega',
      component: KioskLayout,
      children: [
        {
          path: '',
          name: 'entrega',
          component: HomeView,
          meta: { roles: [roles.sectorComedor] },
        },
      ],
    },
    {
      path: '/403',
      name: 'forbidden',
      component: AccessDeniedView,
      meta: { public: true },
    },
    {
      path: '/prueba-http',
      name: 'http-test',
      component: () => import('../views/HttpClientTestView.vue'),
      meta: { public: true },
    },
  ],
})

/**
 * Bloquea rutas sin sesión y redirige a acceso denegado si el rol no está autorizado.
 * La sesión se obtiene del módulo de almacenamiento con la estructura devuelta por la API.
 */
router.beforeEach((to) => {
  if (to.meta.public) return true

  const rolesPermitidos = to.meta.roles ?? []
  if (rolesPermitidos.length === 0) return { name: 'forbidden' }

  const usuario = getUsuario()
  if (!getToken() || !usuario) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  const rolUsuario = usuario?.rol?.nombre

  if (to.name === 'home' && rolUsuario === roles.sectorComedor) {
    return { name: 'entrega' }
  }

  if (!rolesPermitidos.includes(rolUsuario)) {
    return { name: 'forbidden' }
  }

  return true
})

export default router
