import { createRouter, createWebHistory } from 'vue-router'
import AccessDeniedView from '../views/AccessDeniedView.vue'
import LoginView from '../views/LoginView.vue'
import AppLayout from '../layouts/AppLayout.vue'
import KioskLayout from '../layouts/KioskLayout.vue'
import KioskSearchView from '../delivery/views/KioskSearchView.vue'
import SectorPersonnelView from '../personnel/views/SectorPersonnelView.vue'
import PedidosAutorizacionView from '../authorization/views/PedidosAutorizacionView.vue'
import AutorizacionPedidoView from '../authorization/views/AutorizacionPedidoView.vue'
import QuotasView from '../quotas/views/QuotasView.vue'
import SummariesView from '../summaries/views/SummariesView.vue'
import ReportesView from '../reports/views/ReportesView.vue'
import ResidentLunchesView from '../resident-lunches/views/ResidentLunchesView.vue'
import RequestBuilderView from '../request/views/RequestBuilderView.vue'
import RequestDetailView from '../request/views/RequestDetailView.vue'
import RequestHistoryView from '../request/views/RequestHistoryView.vue'
import {
  RUTA_DETALLE_PEDIDO,
  RUTA_EDICION_PEDIDO,
  RUTA_HISTORIAL_PEDIDOS,
} from '../request/routes'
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
  routes: [
    {
      path: '/login',
      name: 'login',
      component: LoginView,
      meta: { public: true, titulo: 'Iniciar sesión' },
    },
    {
      path: '/',
      component: AppLayout,
      children: [
        {
          path: '',
          name: 'home',
          component: () => null,
          meta: {
            roles: rolesOperativos,
          },
        },
        {
          path: 'pedidos',
          name: 'jefe-pedidos',
          component: RequestBuilderView,
          meta: {
            roles: [roles.jefeServicio],
            menu: { label: 'Pedidos', orden: 2 },
            titulo: 'Carga de pedidos del sector',
          },
        },
        {
          path: RUTA_HISTORIAL_PEDIDOS.path,
          name: RUTA_HISTORIAL_PEDIDOS.nombre,
          component: RequestHistoryView,
          meta: {
            roles: [roles.jefeServicio],
            menu: { label: 'Historial de pedidos', orden: 3 },
            titulo: 'Historial de pedidos',
          },
        },
        {
          path: RUTA_EDICION_PEDIDO.path,
          name: RUTA_EDICION_PEDIDO.nombre,
          component: RequestBuilderView,
          meta: {
            roles: [roles.jefeServicio],
            titulo: 'Editar pedido',
          },
        },
        {
          path: 'pedidos/personal',
          name: 'jefe-personal-sector',
          component: SectorPersonnelView,
          meta: {
            roles: [roles.jefeServicio],
            menu: { label: 'Personal del sector', orden: 4 },
            titulo: 'Personal del sector',
          },
        },
        {
          path: RUTA_DETALLE_PEDIDO.path,
          name: RUTA_DETALLE_PEDIDO.nombre,
          component: RequestDetailView,
          meta: {
            roles: [roles.jefeServicio],
            titulo: 'Detalle del pedido',
          },
        },
        {
          // Se conserva el path y el name: obtenerRutaInicialPorRol y el menú ya los usan.
          path: 'autorizaciones/pendientes',
          name: 'alimentacion-pendientes',
          component: PedidosAutorizacionView,
          meta: {
            roles: [roles.servicioAlimentacion], // el guard bloquea a los demás roles
            menu: { label: 'Pedidos y autorizaciones', orden: 2 },
            titulo: 'Pedidos de los sectores',
          },
        },
        {
          // Detalle de un pedido. Sin `meta.menu`: no es una sección del menú, se llega
          // desde la tarjeta del pedido. La consigna exige declarar los roles por ruta.
          // (\\d+) restringe a números y evita chocar con 'autorizaciones/pendientes'.
          path: 'autorizaciones/:id(\\d+)',
          name: 'alimentacion-pedido',
          component: AutorizacionPedidoView,
          props: (route) => ({ id: Number(route.params.id) }), // la vista recibe un Number
          meta: {
            roles: [roles.servicioAlimentacion],
            titulo: 'Revisión de pedido',
          },
        },
        {
          path: 'cupos',
          name: 'alimentacion-cupos',
          component: QuotasView,
          meta: {
            roles: [roles.servicioAlimentacion],
            menu: { label: 'Cupos por sector', orden: 3 },
            titulo: 'Administración de cupos',
          },
        },
        {
          path: 'resumenes',
          name: 'alimentacion-resumenes',
          component: SummariesView,
          meta: {
            roles: [roles.servicioAlimentacion],
            menu: { label: 'Resúmenes y CSV', orden: 4 },
            titulo: 'Resúmenes y exportaciones',
          },
        },
        {
          path: 'reportes',
          name: 'alimentacion-reportes',
          component: ReportesView,
          meta: {
            roles: [roles.servicioAlimentacion],
            menu: { label: 'Reportes', orden: 6 },
            titulo: 'Reportes y estadísticas',
          },
        },
        {
          path: 'almuerzos-residentes',
          name: 'alimentacion-almuerzos-residentes',
          component: ResidentLunchesView,
          meta: {
            roles: [roles.servicioAlimentacion],
            menu: { label: 'Almuerzos de residentes', orden: 5 },
            titulo: 'Almuerzos de residentes',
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
          component: KioskSearchView,
          meta: {
            roles: [roles.sectorComedor],
            titulo: 'Búsqueda de comensales · Modo Kiosco',
          },
        },
      ],
    },
    {
      path: '/comedor/kiosco',
      name: 'comedor-kiosco',
      redirect: { name: 'entrega' },
      meta: { roles: [roles.sectorComedor] },
    },
    {
      path: '/403',
      name: 'forbidden',
      component: AccessDeniedView,
      meta: { public: true, titulo: 'Acceso denegado' },
    },
  ],
})

/**
 * Protege las rutas por sesión y rol, y lleva a cada usuario a su pantalla inicial.
 * Si falta el token o el usuario, limpia cualquier sesión incompleta antes del login.
 */
router.beforeEach((to) => {
  const token = getToken()
  const usuario = getUsuario()
  const rolUsuario = usuario?.rol?.nombre
  const sesionActiva = Boolean(token && usuario && rolesOperativos.includes(rolUsuario))

  if (to.name === 'login') {
    return sesionActiva ? obtenerRutaInicialPorRol(rolUsuario) : true
  }

  if (to.meta.public) return true

  const rolesPermitidos = to.meta.roles ?? []
  if (rolesPermitidos.length === 0) return { name: 'forbidden' }

  if (!token || !usuario) {
    limpiarSesion()
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (!rolesPermitidos.includes(rolUsuario)) return { name: 'forbidden' }

  if (to.name === 'home') return obtenerRutaInicialPorRol(rolUsuario)

  return true
})

export default router
