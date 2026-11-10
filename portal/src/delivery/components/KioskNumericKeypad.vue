<script setup>
/**
 * Teclado numérico en pantalla y visor de DNI para el Modo Kiosco.
 *
 * Incluye un campo de entrada con ``readonly`` e ``inputmode="none"`` para evitar
 * que se despliegue el teclado nativo de la tablet/sistema operativo, validación
 * en vivo del DNI y botones táctiles grandes (>= 48x48 px) con separación amplia
 * para los dígitos 0-9, borrar último dígito, limpiar y buscar.
 */
import { computed } from 'vue'

const props = defineProps({
  /** Valor actual del DNI ingresado. */
  modelValue: {
    type: String,
    default: '',
  },
  /** Mensaje de validación cliente o del servidor asociado al campo DNI. */
  error: {
    type: String,
    default: '',
  },
  /** Indica si hay una búsqueda en curso para deshabilitar el envío repetido. */
  cargando: {
    type: Boolean,
    default: false,
  },
  /** Cantidad máxima de dígitos permitidos para el DNI. */
  maxDigitos: {
    type: Number,
    default: 8,
  },
})

const emit = defineEmits(['update:modelValue', 'buscar', 'limpiar'])

const filasDigitos = [
  ['1', '2', '3'],
  ['4', '5', '6'],
  ['7', '8', '9'],
]

/** Indica si el DNI actual ya cumple la longitud válida (7 u 8 dígitos numéricos). */
const dniCompletoValido = computed(() => /^\d{7,8}$/.test(props.modelValue))

/**
 * Agrega un dígito al DNI actual respetando el máximo permitido.
 *
 * @param {string} digito Carácter numérico entre '0' y '9'.
 */
function presionarDigito(digito) {
  if (props.cargando) return
  if (props.modelValue.length >= props.maxDigitos) return
  emit('update:modelValue', `${props.modelValue}${digito}`)
}

/** Elimina el último dígito ingresado en el visor de DNI. */
function borrarUltimoDigito() {
  if (props.cargando || !props.modelValue) return
  emit('update:modelValue', props.modelValue.slice(0, -1))
}

/** Vacía por completo el campo de DNI y notifica al componente padre. */
function limpiarCampo() {
  if (props.cargando) return
  emit('update:modelValue', '')
  emit('limpiar')
}

/** Dispara la búsqueda por DNI. */
function confirmarBusqueda() {
  if (props.cargando) return
  emit('buscar')
}
</script>

<template>
  <form class="flex flex-col gap-3" novalidate @submit.prevent="confirmarBusqueda">
    <div class="flex flex-col gap-1.5">
      <label for="kiosco-dni-input" class="text-sm font-bold text-slate-900">
        Número de DNI (7 u 8 dígitos)
      </label>

      <div class="relative flex items-center">
        <input
          id="kiosco-dni-input"
          :value="modelValue"
          type="text"
          inputmode="none"
          readonly
          autocomplete="off"
          placeholder="Tocá los números en pantalla…"
          class="min-h-12 w-full cursor-default rounded-xl border-2 py-2 pr-16 pl-3.5 font-mono text-xl font-extrabold tracking-wider text-slate-900 placeholder:font-sans placeholder:text-sm placeholder:font-medium placeholder:tracking-normal placeholder:text-slate-500 focus:ring-4 focus:ring-blue-200 focus:outline-none"
          :class="
            error
              ? 'border-red-500 bg-red-50'
              : dniCompletoValido
                ? 'border-emerald-600 bg-emerald-50'
                : 'border-slate-400 bg-slate-50'
          "
          :aria-invalid="Boolean(error)"
          aria-describedby="kiosco-dni-ayuda kiosco-dni-error"
        />
        <span
          class=" absolute right-3 rounded-md bg-slate-200 px-2 py-0.5 text-xs font-extrabold text-slate-700"
          aria-hidden="true"
        >
          {{ modelValue.length }}/{{ maxDigitos }}
        </span>
      </div>

      <p id="kiosco-dni-ayuda" class="text-xs text-slate-600">
        Usá el teclado táctil de abajo. El teclado del dispositivo permanece desactivado.
      </p>

      <p
        v-if="error"
        id="kiosco-dni-error"
        class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-bold text-red-700"
        role="alert"
        aria-live="polite"
      >
        {{ error }}
      </p>
    </div>

    <div class="grid grid-cols-3 gap-2" role="group" aria-label="Teclado numérico en pantalla">
      <template v-for="(fila, indiceFila) in filasDigitos" :key="indiceFila">
        <button
          v-for="digito in fila"
          :key="digito"
          type="button"
          class="min-h-12 min-w-12 cursor-pointer rounded-xl border border-slate-300 bg-white p-2 text-xl font-extrabold text-slate-900 shadow-2xs select-none transition-colors hover:bg-slate-50 focus:ring-4 focus:ring-blue-200 focus:outline-none active:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-45"
          :disabled="cargando || modelValue.length >= maxDigitos"
          @click="presionarDigito(digito)"
        >
          {{ digito }}
        </button>
      </template>

      <button
        type="button"
        class="min-h-12 min-w-12 cursor-pointer rounded-xl border border-slate-300 bg-slate-100 p-2 text-sm font-bold text-slate-700 select-none transition-colors hover:bg-slate-200 focus:ring-4 focus:ring-blue-200 focus:outline-none disabled:cursor-not-allowed disabled:opacity-45"
        :disabled="cargando || !modelValue"
        aria-label="Limpiar todo el DNI"
        @click="limpiarCampo"
      >
        Limpiar
      </button>

      <button
        type="button"
        class="min-h-12 min-w-12 cursor-pointer rounded-xl border border-slate-300 bg-white p-2 text-xl font-extrabold text-slate-900 shadow-2xs select-none transition-colors hover:bg-slate-50 focus:ring-4 focus:ring-blue-200 focus:outline-none active:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-45"
        :disabled="cargando || modelValue.length >= maxDigitos"
        @click="presionarDigito('0')"
      >
        0
      </button>

      <button
        type="button"
        class="min-h-12 min-w-12 cursor-pointer rounded-xl border border-slate-300 bg-slate-100 p-2 text-sm font-bold text-slate-700 select-none transition-colors hover:bg-slate-200 focus:ring-4 focus:ring-blue-200 focus:outline-none disabled:cursor-not-allowed disabled:opacity-45"
        :disabled="cargando || !modelValue"
        aria-label="Borrar último dígito"
        @click="borrarUltimoDigito"
      >
        ⌫ Borrar
      </button>
    </div>

    <button
      type="submit"
      class="inline-flex min-h-12 w-full cursor-pointer items-center justify-center gap-2 rounded-xl bg-emerald-700 px-4 py-2.5 text-base font-extrabold text-white transition-colors hover:bg-emerald-800 focus:ring-4 focus:ring-emerald-200 focus:outline-none disabled:cursor-wait disabled:opacity-60"
      :disabled="cargando"
      :aria-busy="cargando"
    >
      <span
        v-if="cargando"
        class="size-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
        aria-hidden="true"
      />
      <span>{{ cargando ? 'Buscando comensal…' : 'Buscar por DNI' }}</span>
    </button>
  </form>
</template>
