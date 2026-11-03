import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import AccessDeniedView from '../views/AccessDeniedView.vue'
import LoginView from '../views/LoginView.vue'
import { obtenerRutaInicialPorRol, ROLES_PORTAL } from '../services/auth'
import { getToken, getUsuario, limpiarSesion } from '../services/tokenStorage'

/** Roles operativos que pueden utilizar el portal. */
export const roles = {
  jefeServicio: ROLES_PORTAL.JEFE_SERVICIO,
  servicioAlimentacion: ROLES_PORTAL.SERVICIO_ALIMENTACION,
  sectorComedor: ROLES_PORTAL.SECTOR_COMEDOR,
}

const rolesOperativos = Object.values(roles)

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  // Para agregar una vista, crear su componente .vue y sumar un objeto a `routes`.
  // Ejemplo: { path: '/pedidos', name: 'pedidos', component: () => import('../views/PedidosView.vue'), meta: { roles: [roles.jefeServicio] } }.
  // Para permitir varios roles, incluirlos en el arreglo: [roles.jefeServicio, roles.servicioAlimentacion].
  routes: [
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { public: true },
    },
    {
      path: '/',
      name: 'home',
      component: HomeView,
      meta: { roles: rolesOperativos },
    },
    {
      path: '/pedidos',
      name: 'jefe-pedidos',
      component: HomeView,
      meta: {
        roles: [roles.jefeServicio],
        titulo: 'Carga de pedidos del sector',
      },
    },
    {
      path: '/autorizaciones/pendientes',
      name: 'alimentacion-pendientes',
      component: HomeView,
      meta: {
        roles: [roles.servicioAlimentacion],
        titulo: 'Pedidos pendientes de autorización del día',
      },
    },
    {
      path: '/comedor/kiosco',
      name: 'comedor-kiosco',
      component: HomeView,
      meta: {
        roles: [roles.sectorComedor],
        titulo: 'Búsqueda de comensales · Modo Kiosco',
      },
    },
    {
      path: '/about',
      name: 'about',
      // La carga diferida mantiene esta vista de ejemplo en un archivo separado.
      component: () => import('../views/AboutView.vue'),
      meta: { roles: rolesOperativos },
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
 * Guard global de navegación:
 * - Si el usuario ya tiene sesión e intenta ir a /login, lo lleva a la vista inicial de su rol.
 * - Si la ruta no es pública y no hay sesión válida, limpia el estado local y redirige a /login?redirect=...
 * - Si entra a '/' autenticado, lo redirige a la pantalla inicial de su rol.
 * - Si su rol no está en `meta.roles`, muestra la vista de acceso denegado (/403).
 */
router.beforeEach((to) => {
  const token = getToken()
  const usuario = getUsuario()
  const rolUsuario = usuario?.rol?.nombre
  const sesionActiva = Boolean(token && usuario && rolesOperativos.includes(rolUsuario))

  if (to.name === 'login') {
    if (sesionActiva) {
      return obtenerRutaInicialPorRol(rolUsuario)
    }
    return true
  }

  if (to.meta.public) return true

  const rolesPermitidos = to.meta.roles ?? []
  if (rolesPermitidos.length === 0) return { name: 'forbidden' }

  if (!token || !usuario) {
    limpiarSesion()
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (!rolesPermitidos.includes(rolUsuario)) {
    return { name: 'forbidden' }
  }

  if (to.name === 'home') {
    return obtenerRutaInicialPorRol(rolUsuario)
  }

  return true
})

export default router

// -------------------------- ruta de ejemplo para añadir ------------------------
// 1. Crear la vista, por ejemplo, en `src/views/PedidosView.vue`.
// 2. Copiar este objeto dentro del arreglo `routes` definido arriba y adaptar sus datos.
// {
//   path: '/pedidos',
//   name: 'pedidos',
//   component: () => import('../views/PedidosView.vue'),
//   meta: {
//     roles: [roles.jefeServicio],
//   },
// },
// Para permitir más de un rol, agregar sus constantes al arreglo `roles`.
