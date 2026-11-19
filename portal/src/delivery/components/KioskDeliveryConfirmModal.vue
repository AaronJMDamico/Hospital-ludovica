<script setup>
/**
 * Modal de resumen previo, designación de responsable y confirmación de entrega (Issue I18).
 *
 * - Muestra las personas seleccionadas, el turno de comida y el menú autorizado de cada una.
 * - Exige designar responsable cuando retiran varias personas (una de las personas incluidas
 *   o un tercero con DNI válido, nombre y apellido).
 * - Detalla persona y comida ante un conflicto 409 (comida ya entregada).
 * - Tras confirmar la entrega, muestra el comprobante y reinicia automáticamente la pantalla
 *   luego de unos segundos.
 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import BaseButton from '@/components/buttons/BaseButton.vue'
import BaseInput from '@/components/input/BaseInput.vue'
import BaseModal from '@/components/modal/BaseModal.vue'
import { requerido, validar, validarDni } from '@/services/validators'

const SEGUNDOS_REINICIO_EXITO = 4

const props = defineProps({
  abierto: {
    type: Boolean,
    default: false,
  },
  comida: {
    type: Object,
    required: true,
  },
  personas: {
    type: Array,
    default: () => [],
  },
  registrando: {
    type: Boolean,
    default: false,
  },
  errorEntrega: {
    type: Object,
    default: null,
  },
  personasConflicto: {
    type: Array,
    default: () => [],
  },
  entregaExitosa: {
    type: Object,
    default: null,
  },
})

const emit = defineEmits(['cerrar', 'confirmar', 'finalizar-exito', 'quitar-persona'])

// Tipo de responsable: 'incluida' | 'tercero'
const tipoResponsable = ref('incluida')
const responsablePersonaId = ref(null)

// Datos cuando retira un tercero no incluido
const terceroDni = ref('')
const terceroNombre = ref('')
const terceroApellido = ref('')
const erroresTercero = ref({
  dni: '',
  nombre: '',
  apellido: '',
})
const errorResponsableGeneral = ref('')

// Cuenta regresiva tras confirmar una entrega exitosa
const segundosAutocierre = ref(SEGUNDOS_REINICIO_EXITO)
let intervaloExito = null

const esRetiroMultiple = computed(() => props.personas.length > 1)
const claveComida = computed(() => props.comida?.clave ?? 'almuerzo')

/** Obtiene el nombre del menú autorizado de una persona para la comida seleccionada. */
function menuAutorizadoDe(ficha) {
  return (
    ficha?.comidas?.[claveComida.value]?.tipoMenu?.nombre ?? ficha?.tipoMenu?.nombre ?? 'General'
  )
}

/** Calcula el conteo de viandas por tipo de menú para mostrar en el resumen previo. */
const resumenPorMenu = computed(() => {
  const conteo = new Map()
  for (const ficha of props.personas) {
    const menu = menuAutorizadoDe(ficha)
    conteo.set(menu, (conteo.get(menu) ?? 0) + 1)
  }
  return Array.from(conteo.entries()).map(([nombre, cantidad]) => ({ nombre, cantidad }))
})

/** Descripción legible del responsable que quedará registrado al confirmar. */
const resumenResponsableTexto = computed(() => {
  if (tipoResponsable.value === 'incluida') {
    const idElegido =
      responsablePersonaId.value ??
      (props.personas.length === 1 ? props.personas[0]?.persona?.id : null)
    const encontrada = props.personas.find((f) => f.persona.id === Number(idElegido))
    return encontrada
      ? `${encontrada.persona.nombreCompleto} (DNI ${encontrada.persona.dni})`
      : 'Pendiente de seleccionar'
  }
  const dni = terceroDni.value.trim()
  const nombre = terceroNombre.value.trim()
  const apellido = terceroApellido.value.trim()
  if (!dni && !nombre && !apellido) return 'Tercero (completar DNI, nombre y apellido)'
  return `${apellido || '—'}, ${nombre || '—'} (DNI ${dni || '—'}) · Tercero`
})

/** Reinicia los campos del formulario de responsable al abrir el modal. */
function inicializarFormulario() {
  tipoResponsable.value = 'incluida'
  responsablePersonaId.value =
    props.personas.length === 1 ? (props.personas[0]?.persona?.id ?? null) : null
  terceroDni.value = ''
  terceroNombre.value = ''
  terceroApellido.value = ''
  erroresTercero.value = { dni: '', nombre: '', apellido: '' }
  errorResponsableGeneral.value = ''
}

/** Asigna la persona responsable del grupo y limpia el error de validación. */
function seleccionarResponsableIncluido(personaId) {
  responsablePersonaId.value = personaId
  errorResponsableGeneral.value = ''
}

/** Detiene el temporizador de cierre automático posterior al éxito. */
function limpiarTemporizadorExito() {
  if (intervaloExito) {
    window.clearInterval(intervaloExito)
    intervaloExito = null
  }
}

/** Inicia la cuenta regresiva para volver automáticamente a la búsqueda tras entregar. */
function iniciarCuentaRegresivaExito() {
  limpiarTemporizadorExito()
  segundosAutocierre.value = SEGUNDOS_REINICIO_EXITO
  intervaloExito = window.setInterval(() => {
    segundosAutocierre.value -= 1
    if (segundosAutocierre.value <= 0) {
      limpiarTemporizadorExito()
      emit('finalizar-exito')
    }
  }, 1000)
}

/** Valida los datos del responsable y emite el evento de confirmación hacia la vista. */
function enviarConfirmacion() {
  errorResponsableGeneral.value = ''
  erroresTercero.value = { dni: '', nombre: '', apellido: '' }

  if (tipoResponsable.value === 'incluida') {
    const idElegido =
      responsablePersonaId.value ??
      (props.personas.length === 1 ? props.personas[0]?.persona?.id : null)

    if (!idElegido) {
      errorResponsableGeneral.value =
        'Seleccioná qué persona del listado se hace responsable del retiro.'
      return
    }
    emit('confirmar', { responsable: Number(idElegido) })
    return
  }

  const dniLimpio = terceroDni.value.trim()
  const nombreLimpio = terceroNombre.value.trim()
  const apellidoLimpio = terceroApellido.value.trim()

  const errDni = validar(dniLimpio, [requerido, validarDni])
  const errNombre = nombreLimpio.length < 2 ? 'Ingresá el nombre del responsable.' : ''
  const errApellido = apellidoLimpio.length < 2 ? 'Ingresá el apellido del responsable.' : ''

  erroresTercero.value = {
    dni: errDni,
    nombre: errNombre,
    apellido: errApellido,
  }

  if (errDni || errNombre || errApellido) return

  emit('confirmar', {
    responsable: {
      dni: dniLimpio,
      nombre: nombreLimpio,
      apellido: apellidoLimpio,
    },
  })
}

watch(
  () => props.abierto,
  (abiertoAhora) => {
    if (abiertoAhora) {
      inicializarFormulario()
    } else {
      limpiarTemporizadorExito()
    }
  },
)

watch(
  () => props.entregaExitosa,
  (nuevaEntrega) => {
    if (nuevaEntrega) {
      iniciarCuentaRegresivaExito()
    } else {
      limpiarTemporizadorExito()
    }
  },
)

onBeforeUnmount(() => {
  limpiarTemporizadorExito()
})
</script>

<template>
  <BaseModal
    :open="abierto"
    :badge="entregaExitosa ? '' : `Turno ${comida?.nombre ?? ''}`"
    :title="entregaExitosa ? '' : 'Confirmar entrega de comida'"
    :subtitle="
      entregaExitosa
        ? ''
        : 'Verificá las personas incluidas y el menú autorizado antes de registrar el retiro.'
    "
    max-width="2xl"
    :persistent="registrando || Boolean(entregaExitosa)"
    :show-close-button="!entregaExitosa"
    @close="emit('cerrar')"
  >
    <!-- Pantalla de éxito con retorno automático a la búsqueda -->
    <div v-if="entregaExitosa" class="py-4 text-center" role="status" aria-live="polite">
      <div
        class="mx-auto mb-4 grid size-16 place-items-center rounded-full bg-emerald-100 text-3xl text-emerald-700"
        aria-hidden="true"
      >
        ✓
      </div>
      <h2 class="text-2xl font-extrabold text-slate-900">¡Entrega registrada con éxito!</h2>
      <p class="mt-1 text-sm text-slate-600">
        Se registró el retiro de
        <strong>{{
          entregaExitosa.personasEntregadas?.length ?? entregaExitosa.total ?? 1
        }}</strong>
        {{ (entregaExitosa.personasEntregadas?.length ?? 1) === 1 ? 'comida' : 'comidas' }}
        del turno <strong>{{ entregaExitosa.comidaNombre }}</strong
        >.
      </p>

      <ul
        v-if="entregaExitosa.personasEntregadas?.length"
        class="mx-auto mt-4 max-h-48 max-w-md divide-y divide-slate-200 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-left text-sm"
      >
        <li
          v-for="item in entregaExitosa.personasEntregadas"
          :key="item.id"
          class="flex items-center justify-between gap-2 py-2"
        >
          <div>
            <p class="font-bold text-slate-900">{{ item.nombreCompleto }}</p>
            <p class="text-sm text-slate-500">DNI {{ item.dni }} · {{ item.sectorNombre }}</p>
          </div>
          <span
            class="rounded-full bg-emerald-100 px-2.5 py-0.5 text-sm font-bold text-emerald-800 capitalize"
          >
            Menú {{ item.menuNombre }}
          </span>
        </li>
      </ul>

      <p class="mt-5 text-sm font-medium text-slate-500">
        Volviendo automáticamente a la búsqueda en
        <strong class="text-slate-800">{{ segundosAutocierre }} s</strong>…
      </p>

      <div class="mt-4 flex justify-center">
        <BaseButton variant="primary" @click="emit('finalizar-exito')">
          Nueva búsqueda ahora
        </BaseButton>
      </div>
    </div>

    <!-- Cuerpo del formulario de resumen previo y responsable -->
    <template v-else>
      <BaseAlert
        v-if="personasConflicto.length > 0"
        class="mt-4"
        variant="error"
        :title="
          errorEntrega?.status === 409
            ? 'Conflicto 409: comida ya entregada anteriormente'
            : 'No se pudo registrar la entrega para las siguientes personas'
        "
      >
        <p class="mb-2">
          {{
            errorEntrega?.mensaje ||
            'Alguna de las personas seleccionadas ya retiró esta comida. Quitá a la persona en conflicto para continuar con el resto:'
          }}
        </p>
        <ul class="space-y-1.5">
          <li
            v-for="conflicto in personasConflicto"
            :key="conflicto.id"
            class="flex flex-wrap items-center justify-between gap-2 rounded-md bg-white/80 px-3 py-1.5 text-sm font-semibold text-red-900"
          >
            <span>
              {{ conflicto.nombreCompleto }} (DNI {{ conflicto.dni }}) —
              <strong>{{ conflicto.comidaNombre }}</strong> · Menú {{ conflicto.menuNombre }}
            </span>
            <button
              v-if="personas.length > 1"
              type="button"
              class="min-h-11 cursor-pointer rounded bg-red-100 px-3 py-2 text-sm font-bold text-red-800 hover:bg-red-200"
              @click="emit('quitar-persona', conflicto.id)"
            >
              Quitar del retiro
            </button>
          </li>
        </ul>
      </BaseAlert>

      <ApiErrorNotice v-else-if="errorEntrega" class="mt-4" :error="errorEntrega" />

      <!-- Resumen de personas y menú autorizado -->
      <div class="mt-4">
        <h3 class="text-sm font-bold tracking-wider text-slate-500 uppercase">
          Comensales incluidos ({{ personas.length }})
        </h3>
        <ul
          class="mt-2 max-h-48 divide-y divide-slate-200 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 px-3.5"
        >
          <li
            v-for="ficha in personas"
            :key="ficha.persona.id"
            class="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm"
          >
            <div>
              <p class="font-bold text-slate-900">{{ ficha.persona.nombreCompleto }}</p>
              <p class="text-sm text-slate-600">
                DNI {{ ficha.persona.dni }} · {{ ficha.sector?.nombre ?? 'Sin sector' }}
              </p>
            </div>
            <span
              class="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-sm font-bold text-emerald-800 capitalize"
            >
              ✓ {{ comida?.nombre }} · Menú {{ menuAutorizadoDe(ficha) }}
            </span>
          </li>
        </ul>
      </div>

      <!-- Selección de responsable del retiro -->
      <div class="mt-5 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
        <div>
          <h3 class="text-sm font-extrabold text-slate-900">
            Responsable del retiro
            <span v-if="esRetiroMultiple" class="text-red-600">*</span>
          </h3>
          <p class="text-sm text-slate-600">
            {{
              esRetiroMultiple
                ? 'Por tratarse de un retiro múltiple, es obligatorio indicar quién retira las viandas.'
                : 'Por defecto se registra a la misma persona, o podés indicar un tercero.'
            }}
          </p>
        </div>

        <div class="mt-3 grid grid-cols-2 gap-2" role="radiogroup" aria-label="Tipo de responsable">
          <button
            type="button"
            class="min-h-11 cursor-pointer rounded-lg border px-3 py-2 text-sm font-bold transition-colors"
            :class="
              tipoResponsable === 'incluida'
                ? 'border-blue-600 bg-blue-600 text-white'
                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-100'
            "
            @click="tipoResponsable = 'incluida'"
          >
            {{ esRetiroMultiple ? 'Persona incluida en el retiro' : 'Retira en persona' }}
          </button>
          <button
            type="button"
            class="min-h-11 cursor-pointer rounded-lg border px-3 py-2 text-sm font-bold transition-colors"
            :class="
              tipoResponsable === 'tercero'
                ? 'border-blue-600 bg-blue-600 text-white'
                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-100'
            "
            @click="tipoResponsable = 'tercero'"
          >
            Retira un tercero (DNI y nombre)
          </button>
        </div>

        <div v-if="tipoResponsable === 'incluida'" class="mt-3">
          <template v-if="esRetiroMultiple">
            <p class="mb-2 text-sm font-bold text-slate-700">
              Tocá quién retira las comidas del grupo:
            </p>
            <div
              class="grid max-h-44 grid-cols-1 gap-2 overflow-y-auto sm:grid-cols-2"
              role="radiogroup"
              aria-label="Seleccionar persona responsable del grupo"
            >
              <button
                v-for="ficha in personas"
                :key="ficha.persona.id"
                type="button"
                role="radio"
                :aria-checked="responsablePersonaId === ficha.persona.id"
                class="flex min-h-12 cursor-pointer items-center justify-between gap-2 rounded-xl border-2 px-3 py-2 text-left text-sm font-bold transition-colors focus:ring-4 focus:ring-blue-200 focus:outline-none"
                :class="
                  responsablePersonaId === ficha.persona.id
                    ? 'border-blue-700 bg-blue-700 text-white'
                    : 'border-slate-300 bg-white text-slate-800 hover:bg-slate-100'
                "
                @click="seleccionarResponsableIncluido(ficha.persona.id)"
              >
                <span>{{ ficha.persona.nombreCompleto }}</span>
                <span
                  class="rounded px-1.5 py-0.5 font-mono text-[11px]"
                  :class="
                    responsablePersonaId === ficha.persona.id
                      ? 'bg-white/20 text-white'
                      : 'bg-slate-100 text-slate-700'
                  "
                >
                  DNI {{ ficha.persona.dni }}
                </span>
              </button>
            </div>
          </template>
          <p v-else class="text-sm font-medium text-slate-600">
            Responsable asignado: <strong>{{ personas[0]?.persona?.nombreCompleto }}</strong> (DNI
            {{ personas[0]?.persona?.dni }}).
          </p>

          <p
            v-if="errorResponsableGeneral"
            class="mt-1.5 text-sm font-semibold text-red-600"
            role="alert"
          >
            {{ errorResponsableGeneral }}
          </p>
        </div>

        <div v-else class="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <BaseInput
            id="tercero-dni"
            :model-value="terceroDni"
            label="DNI del tercero"
            type="text"
            inputmode="numeric"
            placeholder="Ej: 30111222"
            :maxlength="8"
            :error="erroresTercero.dni"
            required
            @update:model-value="
              (v) =>
                (terceroDni = String(v ?? '')
                  .replace(/\D+/g, '')
                  .slice(0, 8))
            "
          />
          <BaseInput
            id="tercero-nombre"
            v-model="terceroNombre"
            label="Nombre"
            type="text"
            placeholder="Nombre"
            :maxlength="60"
            :error="erroresTercero.nombre"
            required
          />
          <BaseInput
            id="tercero-apellido"
            v-model="terceroApellido"
            label="Apellido"
            type="text"
            placeholder="Apellido"
            :maxlength="60"
            :error="erroresTercero.apellido"
            required
          />
        </div>
      </div>
      <!-- Resumen previo a confirmar: personas, comida, tipos de menú y responsable -->
      <div
        class="mt-4 rounded-xl border-2 border-blue-200 bg-blue-50/70 p-3.5 text-sm text-slate-800"
        aria-label="Resumen de la entrega a confirmar"
      >
        <p class="font-extrabold uppercase tracking-wider text-blue-900">
          Resumen de la entrega a registrar
        </p>
        <dl class="mt-2 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
          <div>
            <dt class="font-semibold text-slate-600">Comida y cantidad:</dt>
            <dd class="font-extrabold text-slate-900">
              {{ comida?.nombre }} · {{ personas.length }}
              {{ personas.length === 1 ? 'persona' : 'personas' }}
            </dd>
          </div>
          <div>
            <dt class="font-semibold text-slate-600">Tipos de menú:</dt>
            <dd class="font-extrabold capitalize text-slate-900">
              {{ resumenPorMenu.map((m) => `${m.nombre}: ${m.cantidad}`).join(' · ') }}
            </dd>
          </div>
          <div class="sm:col-span-2">
            <dt class="font-semibold text-slate-600">Responsable del retiro:</dt>
            <dd class="font-extrabold text-slate-900">{{ resumenResponsableTexto }}</dd>
          </div>
        </dl>
      </div>
    </template>

    <template v-if="!entregaExitosa" #footer>
      <BaseButton variant="secondary" :disabled="registrando" @click="emit('cerrar')">
        Cancelar
      </BaseButton>
      <BaseButton
        variant="primary"
        :loading="registrando"
        loading-text="Registrando entrega…"
        @click="enviarConfirmacion"
      >
        Confirmar entrega ({{ personas.length }})
      </BaseButton>
    </template>
  </BaseModal>
</template>
