import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import AccessDeniedView from '../views/AccessDeniedView.vue'

/** Roles operativos que pueden utilizar el portal. */
export const roles = {
  jefeServicio: 'Jefe de Servicio',
  servicioAlimentacion: 'Servicio de Alimentacion',
  sectorComedor: 'Sector Comedor',
}

const rolesOperativos = Object.values(roles)

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  // Para agregar una vista, crear su componente .vue y sumar un objeto a `routes`.
  // Ejemplo: { path: '/pedidos', name: 'pedidos', component: () => import('../views/PedidosView.vue'), meta: { roles: [roles.jefeServicio] } }.
  // Para permitir varios roles, incluirlos en el arreglo: [roles.jefeServicio, roles.servicioAlimentacion].
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView,
      meta: { roles: rolesOperativos },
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
    },
  ],
})

/**
 * Bloquea rutas sin sesión y redirige a acceso denegado si el rol no está autorizado.
 * El usuario se espera en sessionStorage con la estructura devuelta por la API.
 */
router.beforeEach((to) => {
  const rolesPermitidos = to.meta.roles

  if (!rolesPermitidos) return true

  try {
    const usuarioGuardado = sessionStorage.getItem('usuario')
    if (!usuarioGuardado) return false

    const usuario = JSON.parse(usuarioGuardado)
    const rolUsuario = usuario?.rol?.nombre

    if (!rolesPermitidos.includes(rolUsuario)) {
      return { name: 'forbidden' }
    }

    return true
  } catch {
    return false
  }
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
