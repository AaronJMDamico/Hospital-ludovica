/**
 * Administra el token y el usuario de la sesión del portal.
 * Usa sessionStorage: se borra al cerrar la pestaña y no se comparte entre ellas.
 * El contenido sigue siendo accesible para JavaScript y debe protegerse frente a XSS.
 */

const CLAVE_TOKEN = 'token'
const CLAVE_USUARIO = 'usuario'
const EVENTO_SESION_CAMBIADA = 'portal:sesion-cambiada'

/** Devuelve el token de la sesión actual.

 * @returns {string|null} Token Bearer o null si no hay sesión.
 */
export function getToken() {
  return sessionStorage.getItem(CLAVE_TOKEN)
}

/** Guarda un token de acceso no vacío.
 *
 * @param {string} token Token Bearer recibido de la API.
 * @throws {TypeError} Si el token no es un texto no vacío.
 */
export function setToken(token) {
  if (typeof token !== 'string' || token.trim() === '') {
    throw new TypeError('El token de acceso debe ser un texto no vacío.')
  }
  sessionStorage.setItem(CLAVE_TOKEN, token)
}

/** Devuelve el usuario guardado o null si falta o está mal formado.
 *
 * @returns {object|null} Datos del usuario autenticado.
 */
export function getUsuario() {
  const usuarioGuardado = sessionStorage.getItem(CLAVE_USUARIO)
  if (!usuarioGuardado) return null

  try {
    return JSON.parse(usuarioGuardado)
  } catch {
    sessionStorage.removeItem(CLAVE_USUARIO)
    return null
  }
}

/** Guarda los datos no sensibles del usuario autenticado.
 *
 * @param {object} usuario Datos devueltos por GET /api/auth/me.
 */
export function setUsuario(usuario) {
  sessionStorage.setItem(CLAVE_USUARIO, JSON.stringify(usuario))
  window.dispatchEvent(new Event(EVENTO_SESION_CAMBIADA))
}

/** Elimina el token y los datos del usuario de la sesión local. */
export function limpiarSesion() {
  sessionStorage.removeItem(CLAVE_TOKEN)
  sessionStorage.removeItem(CLAVE_USUARIO)
  window.dispatchEvent(new Event(EVENTO_SESION_CAMBIADA))
}

/** Nombre del evento para que la interfaz reaccione a cambios de sesión. */
export const eventoSesionCambiada = EVENTO_SESION_CAMBIADA
