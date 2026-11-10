<script setup>
/**
 * Vista principal del Modo Kiosco para tablets del Sector Comedor (Issues I17 + I18).
 *
 * Orquesta el flujo lineal completo de entrega de comidas:
 * - Detecta y destaca automáticamente la comida en curso según los horarios configurados.
 * - Incluye teclado numérico propio en pantalla para DNI, más búsquedas por nombre y sector.
 * - Permite seleccionar comidas de una o varias personas, designar responsable, ver resumen
 *   previo y confirmar la entrega (``POST /api/deliveries``), detallando conflictos 409.
 * - Reinicia automáticamente la pantalla pocos segundos después de entregar y tras 60 segundos
 *   de inactividad descartando la operación en curso.
 * - Incorpora accesos discretos en la esquina superior para consultar entregas y totales del
 *   turno (``GET /api/deliveries`` y ``GET /api/deliveries/summary``) y cerrar sesión.
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import BaseButton from '@/components/buttons/BaseButton.vue'
import BaseInput from '@/components/input/BaseInput.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import ConfirmModal from '@/components/modal/ConfirmModal.vue'
import KioskDeliveryConfirmModal from '@/delivery/components/KioskDeliveryConfirmModal.vue'
import KioskMealSelector from '@/delivery/components/KioskMealSelector.vue'
import KioskNumericKeypad from '@/delivery/components/KioskNumericKeypad.vue'
import KioskSearchResults from '@/delivery/components/KioskSearchResults.vue'
import KioskShiftSummaryModal from '@/delivery/components/KioskShiftSummaryModal.vue'
import { useKioskConnection } from '@/delivery/composables/useKioskConnection'
import { useKioskInactivity } from '@/delivery/composables/useKioskInactivity'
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

// Modales del flujo de entrega, resumen del turno y cierre de sesión
const modalEntregaAbierto = ref(false)
const modalResumenTurnoAbierto = ref(false)
const modalCerrarSesionAbierto = ref(false)
const cerrandoSesion = ref(false)
const avisoInactividad = ref(false)

/** Indica si existe una operación activa en pantalla sujeta al límite de 60 s sin uso. */
const hayOperacionEnCurso = computed(
  () =>
    !deliveryStore.registrandoEntrega &&
    !cerrandoSesion.value &&
    (Boolean(dniBusqueda.value) ||
      Boolean(nombreBusqueda.value) ||
      deliveryStore.busquedaRealizada ||
      deliveryStore.personasSeleccionadas.length > 0 ||
      modalEntregaAbierto.value ||
      modalResumenTurnoAbierto.value),
)

/** Reinicia toda la pantalla a su estado inicial de búsqueda limpia. */
function reiniciarPantallaCompleta({ porInactividad = false } = {}) {
  modoBusqueda.value = 'dni'
  dniBusqueda.value = ''
  dniIntentado.value = false
  nombreBusqueda.value = ''
  errorNombre.value = ''
  modalEntregaAbierto.value = false
  modalResumenTurnoAbierto.value = false
  deliveryStore.reiniciarOperacionKiosco()
  deliveryStore.restaurarComidaPorHorario()
  avisoInactividad.value = porInactividad
}

const { segundosRestantes } = useKioskInactivity({
  estaActivo: () => hayOperacionEnCurso.value,
  alExpirar: () => reiniciarPantallaCompleta({ porInactividad: true }),
  tiempoLimiteMs: 60000,
})

/**
 * Cambia la pestaña de modo de búsqueda y limpia los errores locales de validación.
 *
 * @param {'dni'|'nombre'|'sector'} nuevoModo Pestaña seleccionada.
 */
function cambiarModoBusqueda(nuevoModo) {
  avisoInactividad.value = false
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
  avisoInactividad.value = false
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
  avisoInactividad.value = false
  nombreBusqueda.value = valor
  errorNombre.value = ''
}

/** Valida el DNI en el cliente y solicita la búsqueda al store. */
async function enviarBusquedaDni() {
  avisoInactividad.value = false
  dniIntentado.value = true
  const mensajeValidacion = validar(dniBusqueda.value, [requerido, validarDni])
  if (mensajeValidacion) return
  await deliveryStore.buscarPorDni(dniBusqueda.value)
}

/** Valida el campo de nombre o apellido y solicita la búsqueda al store. */
async function enviarBusquedaNombre() {
  avisoInactividad.value = false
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

/** Abre el modal de confirmación previa para registrar la entrega. */
function abrirModalConfirmarEntrega() {
  if (deliveryStore.personasSeleccionadas.length === 0) return
  avisoInactividad.value = false
  deliveryStore.limpiarErrorEntrega()
  deliveryStore.limpiarUltimaEntregaExitosa()
  modalEntregaAbierto.value = true
}

/** Cierra el modal de confirmación de entrega sin descartar la bandeja. */
function cerrarModalConfirmarEntrega() {
  if (deliveryStore.registrandoEntrega) return
  modalEntregaAbierto.value = false
  deliveryStore.limpiarErrorEntrega()
}

/** Ejecuta el POST /api/deliveries con el responsable seleccionado en el modal. */
async function ejecutarConfirmacionEntrega({ responsable }) {
  try {
    await deliveryStore.confirmarEntregaRetiro({ responsable })
  } catch {
    // El store conserva errorEntrega y personasConflictoEntrega para mostrarlos en el modal
  }
}

/** Quita a una persona en conflicto (409) de la bandeja de retiro desde el modal. */
function quitarPersonaEnConflicto(personaId) {
  const ficha = deliveryStore.personasSeleccionadas.find((item) => item.persona.id === personaId)
  if (ficha) {
    deliveryStore.alternarSeleccionPersona(ficha)
  }
  deliveryStore.limpiarErrorEntrega()
  if (deliveryStore.personasSeleccionadas.length === 0) {
    modalEntregaAbierto.value = false
  }
}

/** Abre el modal discreto de entregas y totales del turno y recarga los datos. */
function abrirModalResumenTurno() {
  avisoInactividad.value = false
  modalResumenTurnoAbierto.value = true
  void deliveryStore.cargarDatosTurno()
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
          class="grid size-10 place-items-center rounded-lg bg-blue-700 text-lg text-white"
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
        <!-- Contador visible en los últimos 15 s antes del reinicio automático por inactividad -->
        <span
          v-if="hayOperacionEnCurso && segundosRestantes <= 15"
          class="inline-flex min-h-10 items-center rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-bold text-amber-900"
          role="status"
          aria-live="polite"
        >
          Reinicio por inactividad en {{ segundosRestantes }} s
        </span>

        <div
          class="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm text-slate-700"
          aria-label="Fecha y hora actual"
        >
          <span>{{ deliveryStore.fechaHoyVisual }}</span>
          <span aria-hidden="true">·</span>
          <strong>{{ deliveryStore.horaActualVisual }} hs</strong>
        </div>

        <!-- Acceso discreto para consultar entregas del turno y totales del día (Issue I18) -->
        <button
          type="button"
          class="min-h-12 cursor-pointer rounded-lg border border-slate-300 bg-slate-50 px-3.5 py-2 text-sm font-bold text-slate-700 transition-colors hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 focus:ring-4 focus:ring-blue-200 focus:outline-none"
          aria-label="Consultar entregas y totales del turno"
          @click="abrirModalResumenTurno"
        >
          Entregas del turno
        </button>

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

    <!-- Aviso informativo cuando la pantalla se reinició por 60 s de inactividad -->
    <BaseAlert
      v-if="avisoInactividad"
      variant="info"
      title="Pantalla reiniciada por inactividad"
    >
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span>
          Transcurrieron 60 segundos sin uso y se descartó la operación en curso para dejar el kiosco listo.
        </span>
        <button
          type="button"
          class="cursor-pointer rounded bg-blue-100 px-2.5 py-1 text-xs font-bold text-blue-800 hover:bg-blue-200"
          @click="avisoInactividad = false"
        >
          Entendido
        </button>
      </div>
    </BaseAlert>

    <!-- Alerta persistente si se pierde conexión con la API (mantiene la sesión activa) -->
    <BaseAlert
      v-if="!conectado"
      variant="warning"
      title="Sin conexión con el servidor"
    >
      <div class="mt-2 flex flex-wrap items-center justify-between gap-4">
        <p class="m-0">
          {{ mensajeDesconexion }} No se podrán buscar ni registrar entregas hasta recuperar la red.
        </p>
        <BaseButton
          variant="secondary"
          :loading="verificandoConexion"
          loading-text="Verificando…"
          @click="comprobarConexionAhora"
        >
          Reintentar conexión ahora
        </BaseButton>
      </div>
    </BaseAlert>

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
        <nav class="mb-4 grid grid-cols-3 gap-1.5" role="tablist" aria-label="Modo de búsqueda">
          <button
            type="button"
            role="tab"
            class="min-h-12 cursor-pointer rounded-lg border px-2 py-2.5 text-sm font-extrabold transition-colors focus:ring-4 focus:ring-blue-200 focus:outline-none"
            :class="
              modoBusqueda === 'dni'
                ? 'border-blue-600 bg-blue-600 text-white'
                : 'border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100'
            "
            :aria-selected="modoBusqueda === 'dni'"
            @click="cambiarModoBusqueda('dni')"
          >
            Por DNI
          </button>
          <button
            type="button"
            role="tab"
            class="min-h-12 cursor-pointer rounded-lg border px-2 py-2.5 text-sm font-extrabold transition-colors focus:ring-4 focus:ring-blue-200 focus:outline-none"
            :class="
              modoBusqueda === 'nombre'
                ? 'border-blue-600 bg-blue-600 text-white'
                : 'border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100'
            "
            :aria-selected="modoBusqueda === 'nombre'"
            @click="cambiarModoBusqueda('nombre')"
          >
            Por Nombre
          </button>
          <button
            type="button"
            role="tab"
            class="min-h-12 cursor-pointer rounded-lg border px-2 py-2.5 text-sm font-extrabold transition-colors focus:ring-4 focus:ring-blue-200 focus:outline-none"
            :class="
              modoBusqueda === 'sector'
                ? 'border-blue-600 bg-blue-600 text-white'
                : 'border-slate-300 bg-slate-50 text-slate-700 hover:bg-slate-100'
            "
            :aria-selected="modoBusqueda === 'sector'"
            @click="cambiarModoBusqueda('sector')"
          >
            Por Sector
          </button>
        </nav>

        <!-- Modo 1: Búsqueda por DNI con teclado numérico propio en pantalla -->
        <div v-if="modoBusqueda === 'dni'" class="flex flex-col gap-3">
          <BaseInput
            id="kiosco-dni"
            :model-value="dniBusqueda"
            label="Número de DNI (7 u 8 dígitos)"
            type="text"
            inputmode="none"
            autocomplete="off"
            placeholder="Tocá los números en pantalla"
            readonly
            :disabled="!conectado || deliveryStore.cargandoBusqueda"
            :error="errorDni"
          />

          <KioskNumericKeypad
            :model-value="dniBusqueda"
            :max-length="8"
            :disabled="!conectado || deliveryStore.cargandoBusqueda"
            :loading="deliveryStore.cargandoBusqueda"
            @update:model-value="actualizarDni"
            @submit="enviarBusquedaDni"
          />
        </div>

        <!-- Modo 2: Búsqueda alternativa por nombre o apellido -->
        <form
          v-else-if="modoBusqueda === 'nombre'"
          class="flex flex-col gap-3"
          novalidate
          @submit.prevent="enviarBusquedaNombre"
        >
          <BaseInput
            id="kiosco-nombre"
            :model-value="nombreBusqueda"
            label="Nombre o apellido del personal"
            type="search"
            autocomplete="off"
            placeholder="Ej: Fernández o Lucía"
            :maxlength="80"
            :disabled="!conectado || deliveryStore.cargandoBusqueda"
            :error="errorNombre"
            @update:model-value="actualizarNombreBusqueda"
          />

          <div class="mt-1 grid grid-cols-1 gap-2">
            <BaseButton
              type="submit"
              variant="primary"
              full-width
              :disabled="!conectado"
              :loading="deliveryStore.cargandoBusqueda"
              loading-text="Buscando…"
            >
              Buscar por nombre
            </BaseButton>
            <BaseButton
              v-if="nombreBusqueda"
              type="button"
              variant="secondary"
              full-width
              :disabled="deliveryStore.cargandoBusqueda"
              @click="actualizarNombreBusqueda('')"
            >
              Limpiar campo
            </BaseButton>
          </div>
        </form>

        <!-- Modo 3: Búsqueda grupal por sector con filtro de pendientes del turno -->
        <div v-else class="flex flex-col gap-3">
          <LoadingSpinner
            v-if="deliveryStore.cargandoSectores"
            etiqueta="Cargando sectores activos…"
          />

          <ApiErrorNotice
            v-else-if="deliveryStore.errorSectores"
            :error="deliveryStore.errorSectores"
            :accion-reintentar="deliveryStore.cargarSectores"
            siempre-reintentar
          />

          <template v-else>
            <div>
              <label for="kiosco-sector" class="mb-2 block text-sm font-medium text-gray-900">
                Seleccioná el sector del hospital
              </label>
              <select
                id="kiosco-sector"
                class="block min-h-12 w-full rounded-lg border border-gray-300 bg-gray-50 p-3 text-base text-gray-900 focus:border-blue-600 focus:ring-2 focus:ring-blue-600 focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
                :value="deliveryStore.sectorSeleccionadoId ?? ''"
                :disabled="!conectado || deliveryStore.cargandoBusqueda"
                @change="deliveryStore.buscarPorSector(Number($event.target.value))"
              >
                <option value="" disabled>Elegí un sector…</option>
                <option
                  v-for="sector in deliveryStore.sectores"
                  :key="sector.id"
                  :value="sector.id"
                >
                  {{ sector.nombre }}
                </option>
              </select>
            </div>

            <label
              class="flex cursor-pointer items-center gap-2.5 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-sm font-semibold text-slate-700"
            >
              <input
                v-model="deliveryStore.soloPendientesSector"
                type="checkbox"
                class="size-5 accent-blue-600"
              />
              <span>
                Mostrar solo con <strong>{{ deliveryStore.comidaSeleccionada.nombre }}</strong> pendiente
              </span>
            </label>

            <BaseButton
              type="button"
              variant="primary"
              full-width
              :disabled="!conectado || !deliveryStore.sectorSeleccionadoId"
              :loading="deliveryStore.cargandoBusqueda"
              loading-text="Consultando sector…"
              @click="deliveryStore.buscarPorSector()"
            >
              Actualizar listado del sector
            </BaseButton>
          </template>
        </div>
      </section>

      <!-- Panel derecho: Resultados nominales y bandeja de selección de retiro -->
      <section
        class="min-h-96 rounded-xl border border-slate-300 bg-white p-4 shadow-2xs"
        aria-label="Resultados de búsqueda"
      >
        <div
          v-if="deliveryStore.cargandoBusqueda"
          class="grid min-h-72 place-items-center"
        >
          <LoadingSpinner etiqueta="Consultando autorizaciones vigentes del día…" />
        </div>

        <ApiErrorNotice
          v-else-if="deliveryStore.errorBusqueda"
          :error="deliveryStore.errorBusqueda"
          :accion-reintentar="reintentarBusquedaActual"
        />

        <EmptyState
          v-else-if="!deliveryStore.busquedaRealizada"
          titulo="Ingresá un DNI, nombre o sector para comenzar"
          :descripcion="`Se verificarán las comidas autorizadas para hoy (${deliveryStore.fechaHoyVisual}) destacando el turno ${deliveryStore.comidaSeleccionada.nombre}.`"
        />

        <EmptyState
          v-else-if="personasEncontradas.length === 0"
          titulo="No se encontraron comidas autorizadas"
          :descripcion="
            modoBusqueda === 'sector' && deliveryStore.soloPendientesSector
              ? `No hay personas con ${deliveryStore.comidaSeleccionada.nombre} pendiente de retirar en ${deliveryStore.ultimaDescripcionBusqueda}.`
              : `No figuran comidas autorizadas para hoy (${deliveryStore.fechaHoyVisual}) con el criterio ${deliveryStore.ultimaDescripcionBusqueda}.`
          "
        >
          <div class="mt-4 flex justify-center">
            <BaseButton
              v-if="modoBusqueda === 'sector' && deliveryStore.soloPendientesSector && deliveryStore.personasAgrupadas.length > 0"
              type="button"
              variant="secondary"
              @click="deliveryStore.soloPendientesSector = false"
            >
              Ver todas las personas del sector ({{ deliveryStore.personasAgrupadas.length }})
            </BaseButton>
          </div>
        </EmptyState>

        <KioskSearchResults
          v-else
          :personas="personasEncontradas"
          :comida-activa="deliveryStore.comidaSeleccionada"
          :seleccionados-ids="deliveryStore.personasSeleccionadasIds"
          :criterio-busqueda="deliveryStore.ultimaDescripcionBusqueda"
          @alternar-seleccion="deliveryStore.alternarSeleccionPersona"
          @seleccionar-pendientes="deliveryStore.seleccionarTodasPendientes(personasEncontradas)"
        />
      </section>
    </div>

    <!-- Bandeja inferior persistente de personas seleccionadas para retirar -->
    <footer
      v-if="deliveryStore.personasSeleccionadas.length > 0"
      class="sticky bottom-3 z-10 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-300 bg-white px-4 py-3 text-slate-900 shadow-lg"
      aria-live="polite"
    >
      <div class="flex flex-wrap items-center gap-3">
        <span class="rounded-full bg-emerald-100 px-3 py-1 text-xs font-extrabold text-emerald-800">
          ✓ {{ deliveryStore.personasSeleccionadas.length }}
          {{ deliveryStore.personasSeleccionadas.length === 1 ? 'persona seleccionada' : 'personas seleccionadas' }}
          para {{ deliveryStore.comidaSeleccionada.nombre }}
        </span>
        <div class="flex flex-wrap gap-1.5">
          <span
            v-for="ficha in deliveryStore.personasSeleccionadas"
            :key="ficha.persona.id"
            class="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-800"
          >
            {{ ficha.persona.nombreCompleto }}
            <button
              type="button"
              class="cursor-pointer border-0 bg-transparent px-1 font-extrabold text-slate-400 hover:text-red-600"
              :aria-label="`Quitar a ${ficha.persona.nombreCompleto}`"
              @click="deliveryStore.alternarSeleccionPersona(ficha)"
            >
              ✕
            </button>
          </span>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <BaseButton
          type="button"
          variant="secondary"
          @click="deliveryStore.limpiarSeleccionRetiro"
        >
          Limpiar selección
        </BaseButton>
        <BaseButton
          type="button"
          variant="primary"
          :disabled="!conectado"
          @click="abrirModalConfirmarEntrega"
        >
          Revisar y confirmar entrega ({{ deliveryStore.personasSeleccionadas.length }})
        </BaseButton>
      </div>
    </footer>

    <!-- Modal de resumen previo, responsable y confirmación de entrega (Issue I18) -->
    <KioskDeliveryConfirmModal
      :abierto="modalEntregaAbierto"
      :comida="deliveryStore.comidaSeleccionada"
      :personas="deliveryStore.personasSeleccionadas"
      :registrando="deliveryStore.registrandoEntrega"
      :error-entrega="deliveryStore.errorEntrega"
      :personas-conflicto="deliveryStore.personasConflictoEntrega"
      :entrega-exitosa="deliveryStore.ultimaEntregaExitosa"
      @cerrar="cerrarModalConfirmarEntrega"
      @confirmar="ejecutarConfirmacionEntrega"
      @quitar-persona="quitarPersonaEnConflicto"
      @finalizar-exito="reiniciarPantallaCompleta"
    />

    <!-- Modal discreto de entregas registradas y totales del día (Issue I18) -->
    <KioskShiftSummaryModal
      :abierto="modalResumenTurnoAbierto"
      :fecha-visual="deliveryStore.fechaHoyVisual"
      :cargando="deliveryStore.cargandoDatosTurno"
      :error="deliveryStore.errorDatosTurno"
      :resumen-dia="deliveryStore.resumenDia"
      :entregas-turno="deliveryStore.entregasTurno"
      :total-entregas-turno="deliveryStore.totalEntregasTurno"
      @cerrar="modalResumenTurnoAbierto = false"
      @actualizar="deliveryStore.cargarDatosTurno"
    />

    <!-- Modal de confirmación para cerrar sesión desde el kiosco -->
    <ConfirmModal
      :abierto="modalCerrarSesionAbierto"
      titulo="¿Cerrar sesión del Modo Kiosco?"
      mensaje="La tablet saldrá de la pantalla de entregas del Sector Comedor y volverá al inicio de sesión."
      texto-confirmar="Sí, cerrar sesión"
      texto-cancelar="Cancelar"
      :peligroso="true"
      :cargando="cerrandoSesion"
      @confirmar="confirmarCierreSesion"
      @cancelar="modalCerrarSesionAbierto = false"
    />
  </main>
</template>
