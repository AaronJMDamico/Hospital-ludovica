<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import BaseButton from '@/components/buttons/BaseButton.vue'
import GoogleLoginButton from '@/components/buttons/GoogleLoginButton.vue'
import BaseCard from '@/components/card/BaseCard.vue'
import BaseInput from '@/components/input/BaseInput.vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import { useFormValidation } from '@/composables/useFormValidation'
import { requerido, validarEmail } from '@/services/validators'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const email = ref('')
const password = ref('')
const cargando = ref(false)
const errorSolicitud = ref(null)
const { errores, validarCampo, validarCambio, validarFormulario, aplicarErroresServidor, limpiarErrores } =
  useFormValidation({
    email: [requerido, validarEmail],
    password: [requerido],
  })

/**
 * Valida que el destino solicitado exista y esté permitido para el rol autenticado.
 *
 * @param {string|null} rolUsuario Rol recibido desde el perfil de sesión.
 * @returns {string|null} Ruta válida o null para usar el destino inicial del rol.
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
  return rolesRuta.length === 0 || rolesRuta.includes(rolUsuario) ? destino : null
}

/** Redirige a la ruta solicitada si el rol tiene acceso, o a su inicio asignado. */
async function redirigirTrasLogin() {
  const destinoPrevio = obtenerRedirectAutorizado(authStore.rol)
  await router.replace(destinoPrevio ?? authStore.rutaInicial())
}

/** Limpia los errores de servidor, validación y avisos anteriores. */
function limpiarMensajes() {
  errorSolicitud.value = null
  limpiarErrores()
  authStore.limpiarAviso()
}

/** Asocia errores 400 a campos conocidos y conserva el resto para la alerta común. */
function presentarError(error, mensajePredeterminado) {
  const erroresDeCampo = error?.status === 400 && aplicarErroresServidor(error.detalles)
  if (!erroresDeCampo) {
    errorSolicitud.value = {
      ...error,
      mensaje: error?.mensaje ?? error?.message ?? mensajePredeterminado,
      reintentable: Boolean(error?.reintentable),
    }
  }
}

/** Actualiza el correo y revalida el campo si ya se había mostrado un error. */
function actualizarEmail(valor) {
  email.value = valor
  errorSolicitud.value = null
  validarCambio('email', valor)
}

/** Actualiza la contraseña y revalida el campo si ya se había mostrado un error. */
function actualizarPassword(valor) {
  password.value = valor
  errorSolicitud.value = null
  validarCambio('password', valor)
}

/** Valida las credenciales e inicia sesión sin permitir solicitudes duplicadas. */
async function iniciarSesion() {
  if (cargando.value) return
  if (!validarFormulario({ email: email.value, password: password.value })) return

  cargando.value = true
  limpiarMensajes()
  try {
    await authStore.iniciarSesion({ email: email.value.trim(), password: password.value })
    await redirigirTrasLogin()
  } catch (error) {
    presentarError(error, 'No se pudo iniciar sesión.')
  } finally {
    cargando.value = false
  }
}

/** Inicia sesión con el ID token entregado por Google Identity Services. */
async function iniciarSesionConGoogle(idToken) {
  if (cargando.value) return
  cargando.value = true
  limpiarMensajes()
  try {
    await authStore.iniciarSesionConGoogle(idToken)
    await redirigirTrasLogin()
  } catch (error) {
    presentarError(error, 'No se pudo iniciar sesión con Google.')
  } finally {
    cargando.value = false
  }
}

/** Presenta un error local cuando Google no entrega una credencial. */
function manejarErrorGoogle(mensaje) {
  limpiarMensajes()
  errorSolicitud.value = { status: 0, mensaje, reintentable: false }
}
</script>

<template>
  <section class="min-h-screen bg-gray-50 flex flex-col items-center justify-center px-6 py-8">
    <BaseCard>
      <div class="flex items-center gap-3 font-semibold text-gray-900">
        <span
          class="flex size-10 items-center justify-center rounded-lg bg-blue-700 text-sm font-bold text-white"
          aria-hidden="true"
        >
          GH
        </span>
        <div>
          <p class="text-base leading-tight">Gestión Hospitalaria</p>
          <p class="text-xs font-normal text-gray-500">Servicio de Alimentación y Dietética</p>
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

      <BaseAlert v-if="authStore.aviso && !errorSolicitud" :variant="authStore.aviso.tipo">
        {{ authStore.aviso.texto }}
      </BaseAlert>

      <ApiErrorNotice
        :error="errorSolicitud"
        :accion-reintentar="errorSolicitud?.reintentable ? iniciarSesion : null"
      />

      <form class="space-y-4" novalidate @submit.prevent="iniciarSesion">
        <BaseInput
          id="email"
          :model-value="email"
          label="Correo electrónico"
          type="email"
          name="email"
          autocomplete="username"
          placeholder="nombre.apellido@hospital.gob.ar"
          :disabled="cargando"
          :error="errores.email"
          required
          @blur="validarCampo('email', email)"
          @update:model-value="actualizarEmail"
        />

        <BaseInput
          id="password"
          :model-value="password"
          label="Contraseña"
          type="password"
          name="password"
          autocomplete="current-password"
          placeholder="••••••••"
          :disabled="cargando"
          :error="errores.password"
          required
          @blur="validarCampo('password', password)"
          @update:model-value="actualizarPassword"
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

      <div class="relative flex py-1 items-center" role="separator">
        <div class="grow border-t border-gray-200"></div>
        <span class="shrink mx-3 text-xs uppercase tracking-wider text-gray-400">
          o continuar con
        </span>
        <div class="grow border-t border-gray-200"></div>
      </div>

      <GoogleLoginButton
        :disabled="cargando"
        @credential="iniciarSesionConGoogle"
        @error="manejarErrorGoogle"
      />
    </BaseCard>
  </section>
</template>
