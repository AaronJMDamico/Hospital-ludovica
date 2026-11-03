<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AsyncButton from '@/components/ui/AsyncButton.vue'
import ApiErrorNotice from '@/components/ui/ApiErrorNotice.vue'
import FormField from '@/components/ui/FormField.vue'
import { useFormValidation } from '@/composables/useFormValidation'
import { http } from '@/services/httpClient'
import { setToken, setUsuario } from '@/services/tokenStorage'
import { requerido, validarEmail } from '@/services/validators'

const route = useRoute()
const router = useRouter()
const email = ref('')
const password = ref('')
const errorSolicitud = ref(null)
const botonAccion = ref(null)
const { errores, validarCampo, validarCambio, validarFormulario, aplicarErroresServidor } =
  useFormValidation({
    email: [requerido, validarEmail],
    password: [requerido],
  })

/** Inicia sesión, valida el token con /me y vuelve a la ruta solicitada.
 *
 * @returns {Promise<void>} No devuelve un valor.
 */
async function iniciarSesion() {
  errorSolicitud.value = null

  try {
    const respuesta = await http.post(
      'auth/login',
      { email: email.value, password: password.value },
      { auth: false },
    )

    setToken(respuesta.token)
    const usuario = await http.get('auth/me')
    setUsuario(usuario)

    const destinoSolicitado = route.query.redirect
    const destinoValido =
      typeof destinoSolicitado === 'string' &&
      destinoSolicitado.startsWith('/') &&
      !destinoSolicitado.startsWith('//') &&
      router.resolve(destinoSolicitado).matched.length > 0 &&
      router.resolve(destinoSolicitado).name !== 'login'

    await router.replace(destinoValido ? destinoSolicitado : { name: 'home' })
  } catch (error) {
    const erroresPorCampo = error.status === 400 && aplicarErroresServidor(error.detalles)
    if (!erroresPorCampo) errorSolicitud.value = error
  }
}

/** Valida los campos y comienza el inicio de sesión solo si son válidos. */
async function validarEIniciarSesion() {
  if (!validarFormulario({ email: email.value, password: password.value })) return
  await iniciarSesion()
}

/** Ejecuta el botón asíncrono al enviar el formulario con Enter. */
function enviarFormulario() {
  void botonAccion.value?.ejecutar()
}
</script>

<template>
  <main class="pagina-login">
    <section class="panel-login" aria-labelledby="titulo-login">
      <p class="etiqueta">Portal operativo</p>
      <h1 id="titulo-login">Iniciar sesión</h1>

      <form novalidate @submit.prevent="enviarFormulario">
        <FormField id="email" etiqueta="Correo electrónico" :error="errores.email" requerido>
          <template #default="{ errorId, tieneError }">
            <input
              id="email"
              v-model.trim="email"
              type="email"
              name="email"
              autocomplete="username"
              :aria-invalid="tieneError"
              :aria-describedby="tieneError ? errorId : undefined"
              @blur="validarCampo('email', email)"
              @input="validarCambio('email', email)"
            />
          </template>
        </FormField>

        <FormField id="password" etiqueta="Contraseña" :error="errores.password" requerido>
          <template #default="{ errorId, tieneError }">
            <input
              id="password"
              v-model="password"
              type="password"
              name="password"
              autocomplete="current-password"
              :aria-invalid="tieneError"
              :aria-describedby="tieneError ? errorId : undefined"
              @blur="validarCampo('password', password)"
              @input="validarCambio('password', password)"
            />
          </template>
        </FormField>

        <ApiErrorNotice
          :error="errorSolicitud"
          :accion-reintentar="errorSolicitud?.reintentable ? validarEIniciarSesion : null"
        />

        <AsyncButton ref="botonAccion" :accion="validarEIniciarSesion" texto-carga="Ingresando…">
          Ingresar
        </AsyncButton>
      </form>
    </section>
  </main>
</template>

<style scoped>
.pagina-login {
  display: grid;
  min-height: 100vh;
  place-items: center;
  padding: 1.5rem;
  background: #f3f4f6;
  color: #1f2937;
  font-family: Arial, sans-serif;
}

.panel-login {
  width: min(100%, 28rem);
  padding: 2rem;
  border-radius: 0.75rem;
  background: #fff;
  box-shadow: 0 10px 25px rgb(15 23 42 / 10%);
}

.etiqueta {
  margin: 0 0 0.5rem;
  color: #4b5563;
  font-size: 0.875rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

h1 {
  margin: 0 0 1.5rem;
  font-size: 1.75rem;
}

form {
  display: grid;
  gap: 0.75rem;
}

label {
  margin-top: 0.5rem;
  font-weight: 700;
}

input {
  min-height: 2.75rem;
  padding: 0.6rem 0.75rem;
  border: 1px solid #9ca3af;
  border-radius: 0.375rem;
  font: inherit;
}

input:focus-visible,
button:focus-visible {
  outline: 3px solid #93c5fd;
  outline-offset: 2px;
}

form :deep(button) {
  min-height: 2.75rem;
  margin-top: 0.5rem;
  padding: 0.65rem 1rem;
  border: 0;
  border-radius: 0.375rem;
  background: #1d4ed8;
  color: #fff;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

form :deep(button:disabled) {
  cursor: wait;
  opacity: 0.65;
}

</style>
