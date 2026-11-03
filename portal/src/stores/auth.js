import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import {
  cerrarSesionRemota,
  loginConCredenciales,
  loginConGoogle,
  obtenerRutaInicialPorRol,
} from '@/services/auth'
import { getToken, getUsuario, limpiarSesion } from '@/services/tokenStorage'

export const useAuthStore = defineStore('auth', () => {
  const usuario = ref(getUsuario())
  const tieneToken = ref(Boolean(getToken()))
  const aviso = ref(null)
  let temporizadorAviso = null

  /**
   * Muestra un mensaje temporal (tipo flash) que desaparece automáticamente.
   *
   * @param {string} texto Mensaje a mostrar.
   * @param {'success'|'info'|'warning'|'error'} [tipo='success'] Variante visual.
   */
  function mostrarAviso(texto, tipo = 'success') {
    if (temporizadorAviso) clearTimeout(temporizadorAviso)
    aviso.value = { texto, tipo }
    temporizadorAviso = setTimeout(() => {
      aviso.value = null
    }, 4000)
  }

  /** Oculta manualmente el aviso actual. */
  function limpiarAviso() {
    if (temporizadorAviso) clearTimeout(temporizadorAviso)
    aviso.value = null
  }

  /** Indica si existe una sesión válida con token y datos de usuario. */
  const estaAutenticado = computed(() => Boolean(tieneToken.value && usuario.value))

  /** Nombre del rol del usuario autenticado, o null si no hay sesión. */
  const rol = computed(() => usuario.value?.rol?.nombre ?? null)

  /** Nombre completo del usuario para mostrar en la interfaz. */
  const nombreCompleto = computed(() => {
    if (!usuario.value) return ''
    return `${usuario.value.nombre ?? ''} ${usuario.value.apellido ?? ''}`.trim()
  })

  /**
   * Sincroniza el estado reactivo del store leyendo desde sessionStorage.
   */
  function sincronizarDesdeStorage() {
    usuario.value = getUsuario()
    tieneToken.value = Boolean(getToken())
  }

  /**
   * Inicia sesión con email y contraseña y actualiza el estado reactivo.
   *
   * @param {{ email: string, password: string }} credenciales
   * @returns {Promise<object>} Usuario autenticado.
   */
  async function iniciarSesion({ email, password }) {
    const datosUsuario = await loginConCredenciales({ email, password })
    usuario.value = datosUsuario
    tieneToken.value = true
    mostrarAviso(`¡Bienvenido/a, ${datosUsuario.nombre}!`, 'success')
    return datosUsuario
  }

  /**
   * Inicia sesión con un ID token de Google y actualiza el estado reactivo.
   *
   * @param {string} idToken
   * @returns {Promise<object>} Usuario autenticado.
   */
  async function iniciarSesionConGoogle(idToken) {
    const datosUsuario = await loginConGoogle(idToken)
    usuario.value = datosUsuario
    tieneToken.value = true
    mostrarAviso(`¡Bienvenido/a, ${datosUsuario.nombre}!`, 'success')
    return datosUsuario
  }

  /**
   * Revoca el token en la API (POST /api/auth/logout) y limpia la sesión local.
   *
   * @returns {Promise<void>}
   */
  async function cerrarSesion() {
    try {
      await cerrarSesionRemota()
    } finally {
      usuario.value = null
      tieneToken.value = false
      mostrarAviso('Sesión cerrada correctamente.', 'info')
    }
  }

  /**
   * Limpia inmediatamente el token y el usuario locales (usado ante un 401).
   */
  function limpiarSesionLocal() {
    limpiarSesion()
    usuario.value = null
    tieneToken.value = false
  }

  /**
   * Devuelve la ruta inicial de Vue Router según el rol del usuario actual.
   *
   * @returns {{ name: string }}
   */
  function rutaInicial() {
    return obtenerRutaInicialPorRol(rol.value)
  }

  return {
    usuario,
    estaAutenticado,
    rol,
    nombreCompleto,
    sincronizarDesdeStorage,
    iniciarSesion,
    iniciarSesionConGoogle,
    cerrarSesion,
    limpiarSesionLocal,
    rutaInicial,
    aviso,
    mostrarAviso,
    limpiarAviso,
  }
})
