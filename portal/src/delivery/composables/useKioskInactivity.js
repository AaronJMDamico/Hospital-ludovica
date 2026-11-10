/**
 * Composable para controlar el reinicio automático por inactividad (60 s) en Modo Kiosco.
 *
 * Escucha interacciones táctiles, de puntero y de teclado. Cuando ``estaActivo()`` es verdadero
 * (por ejemplo, hay una búsqueda abierta o personas seleccionadas en la bandeja) y transcurren
 * 60 segundos sin interacción, ejecuta el callback ``alExpirar`` descartando la operación en curso.
 */

import { onBeforeUnmount, onMounted, ref } from 'vue'

const EVENTOS_ACTIVIDAD = ['pointerdown', 'keydown', 'touchstart', 'wheel', 'input']

/**
 * Configura el detector de inactividad para la pantalla del kiosco.
 *
 * @param {object} opciones Configuración del temporizador.
 * @param {() => boolean} opciones.estaActivo Función que indica si hay una operación en curso.
 * @param {() => void} opciones.alExpirar Callback ejecutado al cumplirse el tiempo de inactividad.
 * @param {number} [opciones.tiempoLimiteMs=60000] Tiempo máximo sin uso en milisegundos (60 s por defecto).
 * @returns {{
 *   segundosRestantes: import('vue').Ref<number>,
 *   registrarActividad: () => void,
 *   detenerTemporizador: () => void
 * }}
 */
export function useKioskInactivity({ estaActivo, alExpirar, tiempoLimiteMs = 60000 }) {
  const totalSegundos = Math.ceil(tiempoLimiteMs / 1000)
  const segundosRestantes = ref(totalSegundos)
  let ultimaActividadMs = Date.now()
  let intervalo = null

  /** Reinicia el contador ante cualquier interacción del operador en la pantalla. */
  function registrarActividad() {
    ultimaActividadMs = Date.now()
    segundosRestantes.value = totalSegundos
  }

  /** Evalúa segundo a segundo si corresponde reiniciar la pantalla por falta de uso. */
  function verificarInactividad() {
    if (!estaActivo()) {
      ultimaActividadMs = Date.now()
      segundosRestantes.value = totalSegundos
      return
    }

    const transcurridoMs = Date.now() - ultimaActividadMs
    const restanteSeg = Math.max(0, Math.ceil((tiempoLimiteMs - transcurridoMs) / 1000))
    segundosRestantes.value = restanteSeg

    if (transcurridoMs >= tiempoLimiteMs) {
      ultimaActividadMs = Date.now()
      segundosRestantes.value = totalSegundos
      alExpirar?.()
    }
  }

  /** Detiene el intervalo de verificación. */
  function detenerTemporizador() {
    if (intervalo) {
      window.clearInterval(intervalo)
      intervalo = null
    }
  }

  onMounted(() => {
    registrarActividad()
    for (const nombreEvento of EVENTOS_ACTIVIDAD) {
      window.addEventListener(nombreEvento, registrarActividad, { passive: true })
    }
    intervalo = window.setInterval(verificarInactividad, 1000)
  })

  onBeforeUnmount(() => {
    for (const nombreEvento of EVENTOS_ACTIVIDAD) {
      window.removeEventListener(nombreEvento, registrarActividad)
    }
    detenerTemporizador()
  })

  return {
    segundosRestantes,
    registrarActividad,
    detenerTemporizador,
  }
}
