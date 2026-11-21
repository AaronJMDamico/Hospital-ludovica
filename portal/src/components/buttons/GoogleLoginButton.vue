<script setup>
import { onMounted, ref } from 'vue'

defineProps({
  /** Deshabilita la interacción mientras hay una petición en curso. */
  disabled: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['credential', 'error'])

const GOOGLE_GSI_URL = 'https://accounts.google.com/gsi/client'
const googleClientId = (import.meta.env.VITE_GOOGLE_CLIENT_ID ?? '').trim()

const contenedorBoton = ref(null)
const disponible = ref(Boolean(googleClientId))

/**
 * Carga el script oficial de Google Identity Services una única vez en el DOM.
 *
 * @returns {Promise<void>}
 */
function cargarScriptGoogle() {
  if (window.google?.accounts?.id) {
    return Promise.resolve()
  }

  return new Promise((resolve, reject) => {
    const existente = document.querySelector(`script[src="${GOOGLE_GSI_URL}"]`)
    if (existente) {
      existente.addEventListener('load', () => resolve(), { once: true })
      existente.addEventListener(
        'error',
        () => reject(new Error('No se pudo cargar Google Identity Services.')),
        { once: true },
      )
      return
    }

    const script = document.createElement('script')
    script.src = GOOGLE_GSI_URL
    script.async = true
    script.defer = true
    script.onload = () => resolve()
    script.onerror = () => reject(new Error('No se pudo cargar Google Identity Services.'))
    document.head.appendChild(script)
  })
}

/**
 * Procesa la respuesta del popup/iframe de Google y emite el ID token hacia el padre.
 *
 * @param {{ credential?: string }} respuesta Objeto devuelto por Google Identity Services.
 */
function manejarCallbackGoogle(respuesta) {
  if (!respuesta?.credential) {
    emit('error', 'No se recibió la credencial de Google.')
    return
  }
  emit('credential', respuesta.credential)
}

/**
 * Inicializa Google Identity Services y renderiza el botón oficial.
 *
 * @returns {Promise<void>}
 */
async function inicializarBoton() {
  if (!googleClientId || !contenedorBoton.value) {
    disponible.value = false
    return
  }

  try {
    await cargarScriptGoogle()
    window.google.accounts.id.initialize({
      client_id: googleClientId,
      callback: manejarCallbackGoogle,
    })
    window.google.accounts.id.renderButton(contenedorBoton.value, {
      type: 'standard',
      theme: 'outline',
      size: 'large',
      text: 'signin_with',
      shape: 'rectangular',
      locale: 'es',
      width: 360,
    })
  } catch {
    disponible.value = false
  }
}

onMounted(() => {
  void inicializarBoton()
})
</script>

<template>
  <div class="flex flex-col items-center w-full">
    <div
      v-show="disponible"
      ref="contenedorBoton"
      class="flex justify-center min-h-11 w-full"
      :class="{ 'pointer-events-none opacity-60': disabled }"
    ></div>
    <p v-if="!disponible" class="text-sm text-center text-gray-500">
      El inicio de sesión con Google no está configurado en este entorno.
    </p>
  </div>
</template>
