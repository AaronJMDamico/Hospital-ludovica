/**
 * Composable de monitoreo periódico de conexión con la API para el Modo Kiosco.
 *
 * Ejecuta verificaciones contra ``GET /api/health`` en intervalos regulares y ante
 * eventos ``online`` / ``offline`` del navegador, informando pérdidas de conexión
 * sin cerrar ni invalidar la sesión activa del turno.
 */

import { onBeforeUnmount, onMounted, ref } from 'vue'
import { verificarSaludApi } from '@/services/delivery'

const INTERVALO_SALUD_POR_DEFECTO_MS = 15000

/**
 * Inicializa el monitor reactivo de conexión con el backend.
 *
 * @param {number} [intervaloMs=15000] Intervalo en milisegundos entre chequeos automáticos.
 * @returns {{
 *   conectado: import('vue').Ref<boolean>,
 *   verificandoConexion: import('vue').Ref<boolean>,
 *   mensajeDesconexion: import('vue').Ref<string>,
 *   comprobarConexionAhora: () => Promise<boolean>
 * }}
 */
export function useKioskConnection(intervaloMs = INTERVALO_SALUD_POR_DEFECTO_MS) {
  const conectado = ref(typeof navigator !== 'undefined' ? navigator.onLine !== false : true)
  const verificandoConexion = ref(false)
  const mensajeDesconexion = ref('')
  let temporizador = null

  /**
   * Consulta ``GET /api/health`` y actualiza el estado reactivo de conectividad.
   *
   * @returns {Promise<boolean>} ``true`` si la conexión está operativa.
   */
  async function comprobarConexionAhora() {
    if (verificandoConexion.value) return conectado.value
    verificandoConexion.value = true
    try {
      const ok = await verificarSaludApi()
      conectado.value = ok
      mensajeDesconexion.value = ok ? '' : 'El servidor no respondió de forma esperada.'
      return ok
    } catch (error) {
      // Si el servidor responde 503, el handler global de mantenimiento toma el control.
      if (error?.status === 503) {
        return false
      }
      conectado.value = false
      mensajeDesconexion.value =
        error?.mensaje ||
        'Se perdió la conexión con el servidor. Tu sesión sigue activa y se reconectará automáticamente.'
      return false
    } finally {
      verificandoConexion.value = false
    }
  }

  /** Maneja el evento nativo cuando el dispositivo recupera red. */
  function alRecuperarRed() {
    void comprobarConexionAhora()
  }

  /** Maneja el evento nativo cuando el dispositivo pierde red. */
  function alPerderRed() {
    conectado.value = false
    mensajeDesconexion.value =
      'Sin conexión de red en la tablet. Tu sesión permanece activa durante todo el turno.'
  }

  onMounted(() => {
    void comprobarConexionAhora()
    temporizador = window.setInterval(() => {
      void comprobarConexionAhora()
    }, intervaloMs)
    window.addEventListener('online', alRecuperarRed)
    window.addEventListener('offline', alPerderRed)
  })

  onBeforeUnmount(() => {
    if (temporizador) {
      window.clearInterval(temporizador)
      temporizador = null
    }
    window.removeEventListener('online', alRecuperarRed)
    window.removeEventListener('offline', alPerderRed)
  })

  return {
    conectado,
    verificandoConexion,
    mensajeDesconexion,
    comprobarConexionAhora,
  }
}
