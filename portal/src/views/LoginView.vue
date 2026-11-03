<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import BaseButton from '@/components/buttons/BaseButton.vue'
import GoogleLoginButton from '@/components/buttons/GoogleLoginButton.vue'
import BaseCard from '@/components/card/BaseCard.vue'
import BaseInput from '@/components/input/BaseInput.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const email = ref('')
const password = ref('')
const cargando = ref(false)
const mensajeError = ref('')
const erroresCampos = ref({})

/**
 * Determina si el parámetro ?redirect= es una ruta interna válida y autorizada
 * para el rol del usuario recién autenticado.
 *
 * @param {string|null} rolUsuario Rol del usuario autenticado.
 * @returns {string|null} Ruta de redirección válida o null.
 */
function obtenerRedirectAutorizado(rolUsuario) {
  const destino = route.query.redirect
  if (typeof destino !== 'string' || !destino.startsWith('/') || destino.startsWith('//')) {
    return null
  }

  const resuelta = router.resolve(destino)
  if (!resuelta.matched.length || resuelta.name === 'login' || resuelta.name === 'forbidden') {
    return null
  }

  const rolesRuta = resuelta.meta?.roles ?? []
  if (rolesRuta.length > 0 && !rolesRuta.includes(rolUsuario)) {
    return null
  }

  return destino
}

/**
 * Redirige a la ruta previa conservada tras un 401 (si corresponde al rol)
 * o a la pantalla inicial del rol del usuario.
 *
 * @returns {Promise<void>}
 */
async function redirigirTrasLogin() {
  const destinoPrevio = obtenerRedirectAutorizado(authStore.rol)
  await router.replace(destinoPrevio ?? authStore.rutaInicial())
}

/**
 * Limpia los errores previos antes de un nuevo intento.
 */
function limpiarErrores() {
  mensajeError.value = ''
  erroresCampos.value = {}
  authStore.limpiarAviso()
}

/**
 * Procesa el error devuelto por la API para mostrarlo en la alerta o en cada campo.
 *
 * @param {object} error Error lanzado por el cliente HTTP.
 * @param {string} mensajePorDefecto Mensaje alternativo si no viene detalle.
 */
function mostrarError(error, mensajePorDefecto) {
  if (error?.detalles && typeof error.detalles === 'object') {
    erroresCampos.value = error.detalles
  }
  mensajeError.value = error?.mensaje ?? error?.message ?? mensajePorDefecto
}

/**
 * Inicia sesión con correo electrónico y contraseña.
 *
 * @returns {Promise<void>}
 */
async function iniciarSesion() {
  cargando.value = true
  limpiarErrores()

  try {
    await authStore.iniciarSesion({
      email: email.value.trim(),
      password: password.value,
    })
    await redirigirTrasLogin()
  } catch (error) {
    mostrarError(error, 'No se pudo iniciar sesión.')
  } finally {
    cargando.value = false
  }
}

/**
 * Inicia sesión con el ID token emitido por Google Identity Services.
 *
 * @param {string} idToken JWT recibido desde Google.
 * @returns {Promise<void>}
 */
async function iniciarSesionConGoogle(idToken) {
  cargando.value = true
  limpiarErrores()

  try {
    await authStore.iniciarSesionConGoogle(idToken)
    await redirigirTrasLogin()
  } catch (error) {
    mostrarError(error, 'No se pudo iniciar sesión con Google.')
  } finally {
    cargando.value = false
  }
}

/**
 * Muestra un error cuando el componente de Google no pudo obtener la credencial.
 *
 * @param {string} mensaje Descripción del problema.
 */
function manejarErrorGoogle(mensaje) {
  limpiarErrores()
  mensajeError.value = mensaje
}
</script>

<template>
  <section class="min-h-screen bg-gray-50 flex flex-col items-center justify-center px-6 py-8">
    <BaseCard>
      <!-- Encabezado institucional -->
      <div class="flex items-center gap-3 font-semibold text-gray-900">
        <span
          class="flex size-10 items-center justify-center rounded-lg bg-blue-700 text-sm font-bold text-white"
          aria-hidden="true"
        >
          GH
        </span>
        <div>
          <p class="text-base leading-tight">Gestión Hospitalaria</p>
          <p class="text-xs font-normal text-gray-500">
            Servicio de Alimentación y Dietética
          </p>
        </div>
      </div>

      <div>
        <h1 class="text-xl font-bold leading-tight tracking-tight text-gray-900 md:text-2xl">
          Iniciar sesión
        </h1>
        <p class="mt-1 text-sm text-gray-600">
          Ingresá con tus credenciales operativas o con tu cuenta de Google.
        </p>
      </div>

      <!-- Aviso de cierre de sesión -->
      <BaseAlert v-if="authStore.aviso && !mensajeError" :variant="authStore.aviso.tipo">
        {{ authStore.aviso.texto }}
      </BaseAlert>
      <!-- Alerta de error general -->
      <BaseAlert v-if="mensajeError" variant="error">
        {{ mensajeError }}
      </BaseAlert>

      <!-- Formulario email y contraseña -->
      <form class="space-y-4" novalidate @submit.prevent="iniciarSesion">
        <BaseInput
          id="email"
          v-model="email"
          label="Correo electrónico"
          type="email"
          name="email"
          autocomplete="username"
          placeholder="nombre.apellido@hospital.gob.ar"
          :disabled="cargando"
          :error="erroresCampos.email"
          required
        />

        <BaseInput
          id="password"
          v-model="password"
          label="Contraseña"
          type="password"
          name="password"
          autocomplete="current-password"
          placeholder="••••••••"
          :disabled="cargando"
          :error="erroresCampos.password"
          required
        />

        <BaseButton
          type="submit"
          variant="primary"
          :loading="cargando"
          loading-text="Ingresando…"
          full-width
        >
          Ingresar
        </BaseButton>
      </form>

      <!-- Separador -->
      <div class="relative flex py-1 items-center" role="separator">
        <div class="grow border-t border-gray-200"></div>
        <span class="shrink mx-3 text-xs uppercase tracking-wider text-gray-400">
          o continuar con
        </span>
        <div class="grow border-t border-gray-200"></div>
      </div>

      <!-- Botón de Google Identity Services -->
      <GoogleLoginButton
        :disabled="cargando"
        @credential="iniciarSesionConGoogle"
        @error="manejarErrorGoogle"
      />
    </BaseCard>
  </section>
</template>
