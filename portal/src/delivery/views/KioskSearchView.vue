<script setup>
/**
 * Vista principal de búsqueda del Modo Kiosco para tablets del Sector Comedor (Issue I17).
 *
 * Se encarga únicamente de la capa de presentación e interacción táctil, delegando el
 * estado operativo y las consultas de dominio en ``useDeliveryStore``:
 * - Detecta y destaca automáticamente la comida en curso según los horarios configurados.
 * - Incluye teclado numérico propio en pantalla para DNI (evitando el teclado del SO).
 * - Permite búsqueda alternativa por nombre o apellido y búsqueda grupal por sector con pendientes.
 * - Monitorea periódicamente ``GET /api/health`` advirtiendo caídas de conexión sin perder sesión.
 * - Ofrece acceso discreto en la esquina superior derecha para cerrar sesión.
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import BaseButton from '@/components/buttons/BaseButton.vue'
import BaseInput from '@/components/input/BaseInput.vue'
import ApiErrorNotice from '@/components/ui/ApiErrorNotice.vue'
import AppMessage from '@/components/ui/AppMessage.vue'
import ConfirmModal from '@/components/ui/ConfirmModal.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import LoadingSpinner from '@/components/ui/LoadingSpinner.vue'
import KioskMealSelector from '@/delivery/components/KioskMealSelector.vue'
import KioskNumericKeypad from '@/delivery/components/KioskNumericKeypad.vue'
import KioskSearchResults from '@/delivery/components/KioskSearchResults.vue'
import { useKioskConnection } from '@/delivery/composables/useKioskConnection'
import { requerido, validar, validarDni } from '@/services/validators'
import { useAuthStore } from '@/stores/auth'
import { useDeliveryStore } from '@/stores/delivery'

const router = useRouter()
const authStore = useAuthStore()
const deliveryStore = useDeliveryStore()

const {
  conectado,
  verificandoConexion,
  mensajeDesconexion,
  comprobarConexionAhora,
} = useKioskConnection(15000)

let temporizadorReloj = null

// Modos de búsqueda: 'dni' | 'nombre' | 'sector'
const modoBusqueda = ref('dni')

// Estado local del formulario de búsqueda por DNI
const dniBusqueda = ref('')
const dniIntentado = ref(false)
const errorDni = computed(() => {
  if (!dniBusqueda.value) {
    return dniIntentado.value ? requerido(dniBusqueda.value) : ''
  }
  if (!/^\d+$/.test(dniBusqueda.value)) {
    return 'El DNI debe contener solo números.'
  }
  if (dniIntentado.value || dniBusqueda.value.length >= 7) {
    return validarDni(dniBusqueda.value)
  }
  return ''
})

// Estado local del formulario de búsqueda por nombre o apellido
const nombreBusqueda = ref('')
const errorNombre = ref('')

// Personas visibles según el modo de búsqueda activo
const personasEncontradas = computed(() =>
  deliveryStore.obtenerPersonasVisibles(modoBusqueda.value),
)

// Confirmación de cierre de sesión desde el acceso discreto
const modalCerrarSesionAbierto = ref(false)
const cerrandoSesion = ref(false)

/**
 * Cambia la pestaña de modo de búsqueda y limpia los errores locales de validación.
 *
 * @param {'dni'|'nombre'|'sector'} nuevoModo Pestaña seleccionada.
 */
function cambiarModoBusqueda(nuevoModo) {
  if (modoBusqueda.value === nuevoModo) return
  modoBusqueda.value = nuevoModo
  deliveryStore.limpiarErrorBusqueda()
  dniIntentado.value = false
  errorNombre.value = ''

  if (
    nuevoModo === 'sector' &&
    deliveryStore.sectores.length === 0 &&
    !deliveryStore.cargandoSectores
  ) {
    void deliveryStore.cargarSectores()
  }
}

/**
 * Actualiza el valor del DNI desde el teclado táctil en pantalla.
 *
 * @param {string} valor Nuevo DNI parcial o completo.
 */
function actualizarDni(valor) {
  dniBusqueda.value = String(valor ?? '').replace(/\D+/g, '').slice(0, 8)
  if (!dniBusqueda.value) {
    dniIntentado.value = false
  }
}

/**
 * Actualiza el campo de búsqueda por nombre y limpia su mensaje de error.
 *
 * @param {string} valor Texto ingresado.
 */
function actualizarNombreBusqueda(valor) {
  nombreBusqueda.value = valor
  errorNombre.value = ''
}

/** Valida el DNI en el cliente y solicita la búsqueda al store. */
async function enviarBusquedaDni() {
  dniIntentado.value = true
  const mensajeValidacion = validar(dniBusqueda.value, [requerido, validarDni])
  if (mensajeValidacion) return
  await deliveryStore.buscarPorDni(dniBusqueda.value)
}

/** Valida el campo de nombre o apellido y solicita la búsqueda al store. */
async function enviarBusquedaNombre() {
  const texto = nombreBusqueda.value.trim()
  if (!texto) {
    errorNombre.value = 'Ingresá un nombre o apellido para buscar.'
    return
  }
  if (texto.length < 2) {
    errorNombre.value = 'Ingresá al menos 2 caracteres.'
    return
  }
  if (texto.length > 80) {
    errorNombre.value = 'El texto no puede superar los 80 caracteres.'
    return
  }
  errorNombre.value = ''
  await deliveryStore.buscarPorNombre(texto)
}

/** Reintenta la última búsqueda ejecutada según la pestaña activa. */
function reintentarBusquedaActual() {
  if (modoBusqueda.value === 'dni') return enviarBusquedaDni()
  if (modoBusqueda.value === 'nombre') return enviarBusquedaNombre()
  return deliveryStore.buscarPorSector()
}

/** Ejecuta el cierre de sesión del operador de comedor tras confirmar en el modal. */
async function confirmarCierreSesion() {
  if (cerrandoSesion.value) return
  cerrandoSesion.value = true
  try {
    deliveryStore.reiniciarOperacionKiosco()
    await authStore.cerrarSesion()
    await router.replace({ name: 'login' })
  } finally {
    cerrandoSesion.value = false
    modalCerrarSesionAbierto.value = false
  }
}

onMounted(() => {
  deliveryStore.actualizarReloj()
  temporizadorReloj = window.setInterval(() => {
    deliveryStore.actualizarReloj()
  }, 30000)
})

onBeforeUnmount(() => {
  if (temporizadorReloj) {
    window.clearInterval(temporizadorReloj)
    temporizadorReloj = null
  }
})
</script>

<template>
  <main class="flex min-h-dvh flex-col gap-3 bg-slate-100 p-3 text-slate-900 md:p-4">
    <!-- Barra superior discreta del modo kiosco -->
    <header
      class="flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 shadow-2xs"
    >
      <div class="flex items-center gap-2.5">
        <span
          class="grid size-10 place-items-center rounded-lg bg-emerald-700 text-lg text-white"
          aria-hidden="true"
        >
          🍽️
        </span>
        <div>
          <h1 class="text-base font-extrabold text-slate-900">Sector Comedor · Modo Kiosco</h1>
          <p class="text-xs text-slate-600">
            Hospital &ldquo;Sor María Ludovica&rdquo;
            <span v-if="authStore.nombreCompleto"> · Operador/a: {{ authStore.nombreCompleto }}</span>
          </p>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div
          class="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm text-slate-700"
          aria-label="Fecha y hora actual"
        >
          <span>{{ deliveryStore.fechaHoyVisual }}</span>
          <span aria-hidden="true">·</span>
          <strong>{{ deliveryStore.horaActualVisual }} hs</strong>
        </div>

        <button
          type="button"
          class="min-h-12 min-w-12 cursor-pointer rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-bold text-slate-700 transition-colors hover:border-red-300 hover:bg-red-50 hover:text-red-700 focus:ring-4 focus:ring-blue-200 focus:outline-none"
          aria-label="Cerrar sesión del Sector Comedor"
          @click="modalCerrarSesionAbierto = true"
        >
          Cerrar sesión
        </button>
      </div>
    </header>

    <!-- Alerta persistente si se pierde conexión con la API (mantiene la sesión activa) -->
    <AppMessage
      v-if="!conectado"
      tipo="advertencia"
      titulo="Conexión interrumpida con el servidor"
    >
      <div class="flex flex-wrap items-center justify-between gap-2.5">
        <p class="text-sm font-semibold">
          {{ mensajeDesconexion }}
        </p>
        <button
          type="button"
          class="min-h-12 cursor-pointer rounded-lg border-2 border-amber-800 bg-white px-3.5 py-2 text-sm font-extrabold text-amber-800 hover:bg-amber-50 disabled:opacity-60"
          :disabled="verificandoConexion"
          @click="comprobarConexionAhora"
        >
          {{ verificandoConexion ? 'Verificando…' : 'Probar conexión ahora' }}
        </button>
      </div>
    </AppMessage>

    <!-- Selector de turno de comida (automático según horario + cambio manual táctil) -->
    <KioskMealSelector
      :comidas="deliveryStore.comidasConHorarios"
      :comida-seleccionada-id="deliveryStore.comidaSeleccionadaId"
      :comida-automatica-id="deliveryStore.comidaAutomaticaId"
      :en-horario-activo="deliveryStore.enHorarioActivo"
      @seleccionar="deliveryStore.seleccionarComidaManual"
      @restaurar-horario="deliveryStore.restaurarComidaPorHorario"
    />

    <!-- Cuerpo en grilla adaptable a tablet vertical (1 columna) y horizontal (2 columnas) -->
    <div class="grid grid-cols-1 items-start gap-3.5 lg:grid-cols-[minmax(19.5rem,23.5rem)_minmax(0,1fr)]">
      <!-- Panel izquierdo: Modos de búsqueda y controles de entrada -->
      <section
        class="rounded-xl border border-slate-300 bg-white p-4 shadow-2xs"
        aria-label="Búsqueda de comensales"
      >
        <div class="mb-3.5 grid grid-cols-3 gap-1.5" role="tablist" aria-label="Modo de búsqueda">
          <button
            type="button"
            role="tab"
            :aria-selected="modoBusqueda === 'dni'"
            class="min-h-12 cursor-pointer rounded-xl border-2 px-2 py-2 text-sm font-extrabold transition-colors focus:ring-4 focus:ring-blue-200 focus:outline-none"
            :class="
              modoBusqueda === 'dni'
                ? 'border-blue-700 bg-blue-50 text-blue-800'
                : 'border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100'
            "
            @click="cambiarModoBusqueda('dni')"
          >
            🔢 Por DNI
          </button>

          <button
            type="button"
            role="tab"
            :aria-selected="modoBusqueda === 'nombre'"
            class="min-h-12 cursor-pointer rounded-xl border-2 px-2 py-2 text-sm font-extrabold transition-colors focus:ring-4 focus:ring-blue-200 focus:outline-none"
            :class="
              modoBusqueda === 'nombre'
                ? 'border-blue-700 bg-blue-50 text-blue-800'
                : 'border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100'
            "
            @click="cambiarModoBusqueda('nombre')"
          >
            🔤 Nombre / Apellido
          </button>

          <button
            type="button"
            role="tab"
            :aria-selected="modoBusqueda === 'sector'"
            class="min-h-12 cursor-pointer rounded-xl border-2 px-2 py-2 text-sm font-extrabold transition-colors focus:ring-4 focus:ring-blue-200 focus:outline-none"
            :class="
              modoBusqueda === 'sector'
                ? 'border-blue-700 bg-blue-50 text-blue-800'
                : 'border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100'
            "
            @click="cambiarModoBusqueda('sector')"
          >
            🏥 Grupo por Sector
          </button>
        </div>

        <!-- Modo 1: Búsqueda por DNI con teclado numérico propio en pantalla -->
        <div v-if="modoBusqueda === 'dni'">
          <KioskNumericKeypad
            :model-value="dniBusqueda"
            :error="errorDni"
            :cargando="deliveryStore.cargandoBusqueda"
            @update:model-value="actualizarDni"
            @buscar="enviarBusquedaDni"
            @limpiar="deliveryStore.limpiarResultadosBusqueda"
          />
        </div>

        <!-- Modo 2: Búsqueda alternativa por Nombre o Apellido -->
        <form
          v-else-if="modoBusqueda === 'nombre'"
          class="flex flex-col gap-3"
          novalidate
          @submit.prevent="enviarBusquedaNombre"
        >
          <BaseInput
            id="kiosco-nombre-input"
            :model-value="nombreBusqueda"
            label="Nombre o apellido del comensal"
            type="search"
            name="nombre"
            placeholder="Ej.: Pérez, Lucía, Gómez…"
            :disabled="deliveryStore.cargandoBusqueda"
            :error="errorNombre"
            required
            @update:model-value="actualizarNombreBusqueda"
          />

          <div class="grid grid-cols-[1fr_2fr] gap-2">
            <BaseButton
              type="button"
              variant="secondary"
              class="min-h-12"
              :disabled="deliveryStore.cargandoBusqueda || !nombreBusqueda"
              @click="
                nombreBusqueda = '';
                errorNombre = '';
                deliveryStore.limpiarResultadosBusqueda()
              "
            >
              Limpiar
            </BaseButton>

            <BaseButton
              type="submit"
              variant="primary"
              class="min-h-12"
              :loading="deliveryStore.cargandoBusqueda"
              loading-text="Buscando…"
            >
              Buscar por nombre
            </BaseButton>
          </div>
        </form>

        <!-- Modo 3: Búsqueda grupal por Sector -->
        <div v-else class="flex flex-col gap-3">
          <div class="rounded-xl border border-slate-300 bg-slate-50 px-3 py-2">
            <label
              class="flex min-h-9 cursor-pointer items-center gap-2.5 text-sm text-slate-800"
              for="kiosco-solo-pendientes"
            >
              <input
                id="kiosco-solo-pendientes"
                v-model="deliveryStore.soloPendientesSector"
                type="checkbox"
                class="size-5 shrink-0 accent-emerald-700"
              />
              <span>
                Mostrar solo personas con
                <strong>{{ deliveryStore.comidaSeleccionada?.nombre }}</strong>
                pendiente de retirar
              </span>
            </label>
          </div>

          <LoadingSpinner
            v-if="deliveryStore.cargandoSectores"
            etiqueta="Cargando sectores del hospital…"
          />

          <ApiErrorNotice
            v-else-if="deliveryStore.errorSectores"
            :error="deliveryStore.errorSectores"
            :accion-reintentar="deliveryStore.cargarSectores"
            siempre-reintentar
          />

          <div
            v-else
            class="grid max-h-88 grid-cols-2 gap-2 overflow-y-auto pr-1"
            role="listbox"
            aria-label="Sectores activos"
          >
            <button
              v-for="sector in deliveryStore.sectores"
              :key="sector.id"
              type="button"
              role="option"
              :aria-selected="sector.id === deliveryStore.sectorSeleccionadoId"
              class="min-h-12 cursor-pointer rounded-xl border-2 px-3 py-2 text-left text-sm font-bold transition-colors focus:ring-4 focus:ring-blue-200 focus:outline-none disabled:opacity-50"
              :class="
                sector.id === deliveryStore.sectorSeleccionadoId
                  ? 'border-emerald-700 bg-emerald-700 text-white'
                  : 'border-slate-300 bg-white text-slate-800 hover:bg-slate-50'
              "
              :disabled="deliveryStore.cargandoBusqueda"
              @click="deliveryStore.buscarPorSector(sector.id)"
            >
              {{ sector.nombre }}
            </button>
          </div>
        </div>
      </section>

      <!-- Panel derecho: Resultados y personas seleccionadas para la operación de retiro -->
      <section
        class="flex flex-col gap-3 rounded-xl border border-slate-300 bg-white p-4 shadow-2xs"
        aria-live="polite"
      >
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2.5">
          <div>
            <h2 class="text-lg font-extrabold text-slate-900">
              Comidas autorizadas del día ({{ deliveryStore.fechaHoyVisual }})
            </h2>
            <p class="mt-0.5 text-sm text-slate-600">
              Turno seleccionado:
              <strong>{{ deliveryStore.comidaSeleccionada?.nombre }}</strong>
              ({{ deliveryStore.comidaSeleccionada?.inicio }} a
              {{ deliveryStore.comidaSeleccionada?.fin }} hs)
              <span v-if="deliveryStore.ultimaDescripcionBusqueda">
                · Búsqueda: <strong>{{ deliveryStore.ultimaDescripcionBusqueda }}</strong>
              </span>
            </p>
          </div>
        </div>

        <!-- Resumen de personas agregadas a la operación de retiro en curso -->
        <div
          v-if="deliveryStore.personasSeleccionadas.length > 0"
          class="flex flex-wrap items-center justify-between gap-2.5 rounded-xl border-2 border-emerald-300 bg-emerald-50 px-3.5 py-2.5"
        >
          <div class="flex items-center gap-2.5">
            <span
              class="grid size-9 shrink-0 place-items-center rounded-lg bg-emerald-700 text-base font-extrabold text-white"
            >
              {{ deliveryStore.personasSeleccionadas.length }}
            </span>
            <div>
              <p class="text-sm font-extrabold text-emerald-900">
                {{
                  deliveryStore.personasSeleccionadas.length === 1
                    ? '1 persona seleccionada para retirar'
                    : `${deliveryStore.personasSeleccionadas.length} personas seleccionadas en este retiro`
                }}
                ({{ deliveryStore.comidaSeleccionada?.nombre }})
              </p>
              <p class="mt-0.5 text-xs text-emerald-800">
                {{
                  deliveryStore.personasSeleccionadas
                    .map((p) => `${p.persona.nombreCompleto} (DNI ${p.persona.dni})`)
                    .join(' · ')
                }}
              </p>
            </div>
          </div>

          <button
            type="button"
            class="min-h-12 cursor-pointer rounded-lg border border-emerald-700 bg-white px-3 py-2 text-xs font-extrabold text-emerald-800 transition-colors hover:bg-emerald-100"
            @click="deliveryStore.limpiarSeleccionRetiro"
          >
            Vaciar selección
          </button>
        </div>

        <div v-if="deliveryStore.cargandoBusqueda" class="grid place-items-center py-8">
          <LoadingSpinner etiqueta="Consultando autorizaciones vigentes del día…" />
        </div>

        <ApiErrorNotice
          v-else-if="deliveryStore.errorBusqueda"
          :error="deliveryStore.errorBusqueda"
          :accion-reintentar="reintentarBusquedaActual"
          siempre-reintentar
        />

        <EmptyState
          v-else-if="!deliveryStore.busquedaRealizada"
          titulo="Buscá un comensal o un sector para comenzar"
          descripcion="Ingresá el DNI con el teclado táctil, escribí el nombre o elegí un sector para verificar sus comidas autorizadas de hoy."
        />

        <EmptyState
          v-else-if="personasEncontradas.length === 0"
          titulo="No se encontraron comidas autorizadas"
          :descripcion="
            modoBusqueda === 'sector' && deliveryStore.soloPendientesSector
              ? `No hay personas con ${deliveryStore.comidaSeleccionada?.nombre} pendiente de retiro hoy en ${deliveryStore.ultimaDescripcionBusqueda}.`
              : `No figuran pedidos autorizados en la fecha actual (${deliveryStore.fechaHoyVisual}) para ${deliveryStore.ultimaDescripcionBusqueda}.`
          "
        />

        <KioskSearchResults
          v-else
          :personas="personasEncontradas"
          :comida-seleccionada-id="deliveryStore.comidaSeleccionadaId"
          :nombre-comida-seleccionada="deliveryStore.comidaSeleccionada?.nombre ?? ''"
          :personas-seleccionadas-ids="deliveryStore.personasSeleccionadasIds"
          @alternar-persona="deliveryStore.alternarSeleccionPersona"
          @seleccionar-todas-pendientes="
            deliveryStore.seleccionarTodasPendientes(personasEncontradas)
          "
        />
      </section>
    </div>

    <!-- Modal de confirmación para cerrar sesión desde la tablet -->
    <ConfirmModal
      :abierto="modalCerrarSesionAbierto"
      titulo="¿Cerrar sesión en este dispositivo?"
      mensaje="Se cerrará la sesión activa del Sector Comedor en la tablet."
      texto-confirmar="Cerrar sesión"
      texto-cancelar="Seguir operando"
      :cargando="cerrandoSesion"
      @confirmar="confirmarCierreSesion"
      @cancelar="modalCerrarSesionAbierto = false"
    />
  </main>
</template>
