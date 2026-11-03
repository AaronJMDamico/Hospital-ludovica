import { http } from './httpClient'
import { limpiarSesion, setToken, setUsuario } from './tokenStorage'

/** Roles operativos habilitados en el portal. */
export const ROLES_PORTAL = {
  JEFE_SERVICIO: 'Jefe de Servicio',
  SERVICIO_ALIMENTACION: 'Servicio de Alimentacion',
  SECTOR_COMEDOR: 'Sector Comedor',
}

/**
 * Mapa de nombre de ruta inicial según el rol del usuario:
 * - Jefe de Servicio -> carga de pedidos de su sector
 * - Servicio de Alimentación -> pedidos pendientes de autorización del día
 * - Sector Comedor -> búsqueda del modo kiosco
 */
export const RUTA_INICIAL_POR_ROL = {
  [ROLES_PORTAL.JEFE_SERVICIO]: 'jefe-pedidos',
  [ROLES_PORTAL.SERVICIO_ALIMENTACION]: 'alimentacion-pendientes',
  [ROLES_PORTAL.SECTOR_COMEDOR]: 'comedor-kiosco',
}

/**
 * Devuelve el destino de Vue Router correspondiente a la pantalla inicial del rol.
 *
 * @param {string|null|undefined} nombreRol Nombre del rol devuelto por la API.
 * @returns {{ name: string }} Objeto de ruta para Vue Router.
 */
export function obtenerRutaInicialPorRol(nombreRol) {
  const nombreRuta = RUTA_INICIAL_POR_ROL[nombreRol] ?? 'home'
  return { name: nombreRuta }
}

/**
 * Completa el inicio de sesión guardando el token y consultando GET /api/auth/me.
 * Si /auth/me falla, limpia el token para no dejar una sesión incompleta.
 *
 * @param {string} token Token Bearer emitido por la API.
 * @returns {Promise<object>} Usuario autenticado devuelto por /api/auth/me.
 */
async function establecerSesionConToken(token) {
  setToken(token)
  try {
    const usuario = await http.get('auth/me')
    setUsuario(usuario)
    return usuario
  } catch (error) {
    limpiarSesion()
    throw error
  }
}

/**
 * Inicia sesión con correo electrónico y contraseña contra POST /api/auth/login
 * y luego obtiene el perfil con GET /api/auth/me.
 *
 * @param {{ email: string, password: string }} credenciales Credenciales del usuario.
 * @returns {Promise<object>} Datos del usuario autenticado.
 */
export async function loginConCredenciales({ email, password }) {
  const respuesta = await http.post('auth/login', { email, password }, { auth: false })
  return establecerSesionConToken(respuesta.token)
}

/**
 * Inicia sesión con un ID token de Google contra POST /api/auth/google
 * y luego obtiene el perfil con GET /api/auth/me.
 *
 * @param {string} idToken JWT devuelto por Google Identity Services.
 * @returns {Promise<object>} Datos del usuario autenticado.
 */
export async function loginConGoogle(idToken) {
  const respuesta = await http.post('auth/google', { id_token: idToken }, { auth: false })
  return establecerSesionConToken(respuesta.token)
}

/**
 * Cierra la sesión actual en el servidor (POST /api/auth/logout) y limpia el estado local.
 *
 * @returns {Promise<void>}
 */
export async function cerrarSesionRemota() {
  try {
    await http.post('auth/logout')
  } finally {
    limpiarSesion()
  }
}
