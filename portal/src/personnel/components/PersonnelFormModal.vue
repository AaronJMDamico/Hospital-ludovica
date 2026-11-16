<script setup>
/** Formulario modal para crear o editar una ficha de Personal Fijo del sector. */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import BaseInput from '@/components/input/BaseInput.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import { useFormValidation } from '@/composables/useFormValidation'
import {
  actualizarPersonal,
  crearPersonal,
  obtenerCatalogosPersonal,
} from '@/services/personnel'

const props = defineProps({
  persona: { type: Object, default: null },
  sectorId: { type: Number, required: true },
})

const emit = defineEmits(['cancelar', 'guardado'])
const esEdicion = computed(() => Boolean(props.persona?.id))
const titulo = computed(() => (esEdicion.value ? 'Editar personal fijo' : 'Agregar personal fijo'))
const datos = reactive({ dni: '', nombre: '', apellido: '', tipo_menu_id: '' })
const tiposMenu = ref([])
const tipoPersonalFijoId = ref(null)
const cargandoCatalogos = ref(true)
const guardando = ref(false)
const errorGeneral = ref('')
const reglas = {
  dni: [(valor) => validarDni(valor)],
  nombre: [(valor) => validarNombre(valor, 'nombre')],
  apellido: [(valor) => validarNombre(valor, 'apellido')],
  tipo_menu_id: [(valor) => (String(valor ?? '').trim() ? '' : 'Seleccioná un tipo de menú.')],
}
const { errores, validarCampo, validarFormulario, validarCambio, aplicarErroresServidor, limpiarErrores } =
  useFormValidation(reglas)

/** Replica la normalización y el formato de DNI que aplica el backend. */
function validarDni(valor) {
  const dni = normalizarDni(valor)
  if (!dni) return 'El DNI es obligatorio.'
  return /^\d{7,8}$/.test(dni) ? '' : 'El DNI debe contener solo números (7 u 8 dígitos).'
}

/** Replica la normalización, longitud y caracteres admitidos por el backend. */
function validarNombre(valor, campo) {
  const nombre = normalizarTexto(valor)
  if (!nombre) return `El ${campo} es obligatorio.`
  const longitud = [...nombre].length
  if (longitud < 2 || longitud > 80) return `El ${campo} debe tener entre 2 y 80 caracteres.`
  return /^[\p{L}]+(?:[ '\-][\p{L}]+)*$/u.test(nombre)
    ? ''
    : `El ${campo} solo puede contener letras, espacios, guiones y apóstrofes.`
}

/** Normaliza el DNI igual que el validador de la API antes de validarlo o enviarlo. */
function normalizarDni(valor) {
  return String(valor ?? '').trim().replace(/\s+/g, ' ').replaceAll('.', '')
}

/** Quita espacios al inicio y al final y colapsa espacios internos. */
function normalizarTexto(valor) {
  return String(valor ?? '').trim().replace(/\s+/g, ' ')
}

/** Copia los datos de la persona al formulario y limpia errores previos. */
function cargarDatosPersona(persona) {
  datos.dni = persona?.dni ?? ''
  datos.nombre = persona?.nombre ?? ''
  datos.apellido = persona?.apellido ?? ''
  datos.tipo_menu_id = persona?.tipo_menu?.id ? String(persona.tipo_menu.id) : ''
  limpiarErrores()
  errorGeneral.value = ''
}

/** Carga catálogos y detecta el tipo fijo para que no pueda cambiarse desde el formulario. */
async function cargarCatalogos() {
  cargandoCatalogos.value = true
  try {
    const catalogos = await obtenerCatalogosPersonal()
    tiposMenu.value = catalogos.tiposMenu
    tipoPersonalFijoId.value = catalogos.tiposPersonal.find((tipo) => tipo.requiere_sector)?.id ?? null
    if (!tipoPersonalFijoId.value) {
      errorGeneral.value = 'No se encontró el tipo Personal Fijo en los catálogos.'
    }
  } catch (error) {
    errorGeneral.value = error?.mensaje ?? error?.message ?? 'No se pudieron cargar los tipos de menú.'
  } finally {
    cargandoCatalogos.value = false
  }
}

/** Valida datos localmente y crea o actualiza la ficha mediante la API. */
async function guardar() {
  errorGeneral.value = ''
  const valoresNormalizados = {
    dni: normalizarDni(datos.dni),
    nombre: normalizarTexto(datos.nombre),
    apellido: normalizarTexto(datos.apellido),
    tipo_menu_id: datos.tipo_menu_id,
  }
  if (!validarFormulario(valoresNormalizados)) return
  if (!tipoPersonalFijoId.value) {
    errorGeneral.value = 'No se pudo determinar el tipo Personal Fijo.'
    return
  }

  guardando.value = true
  try {
    const body = {
      ...valoresNormalizados,
      tipo_personal_id: tipoPersonalFijoId.value,
      sector_id: props.sectorId,
    }
    const persona = esEdicion.value
      ? await actualizarPersonal(props.persona.id, body)
      : await crearPersonal(body)
    emit('guardado', persona)
  } catch (error) {
    const detallesAplicados = aplicarErroresServidor(error?.detalles)
    if (!detallesAplicados) {
      errorGeneral.value = error?.mensaje ?? error?.message ?? 'No se pudo guardar la ficha.'
    }
  } finally {
    guardando.value = false
  }
}

/** Actualiza el modelo de un campo y revalida si ya se había mostrado su error. */
function actualizarCampo(campo, valor) {
  datos[campo] = valor
  validarCambio(campo, valor)
}

watch(() => props.persona, cargarDatosPersona, { immediate: true })
onMounted(cargarCatalogos)
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-60 grid place-items-center overflow-y-auto bg-slate-900/60 p-4" @click.self="!guardando && emit('cancelar')">
      <section
        class="max-h-[calc(100dvh-2rem)] w-full max-w-136 overflow-y-auto rounded-[.9rem] bg-white p-5 text-slate-900 shadow-[0_20px_50px_rgb(15_23_42/25%)] max-[480px]:p-4"
        role="dialog"
        aria-modal="true"
        aria-labelledby="ficha-modal-titulo"
        @keydown.esc="!guardando && emit('cancelar')"
      >
        <header class="flex items-center justify-between gap-4">
          <h2 id="ficha-modal-titulo" class="m-0 text-[1.3rem]">{{ titulo }}</h2>
          <button type="button" class="h-10 w-10 rounded-md bg-slate-100 text-2xl text-slate-700 hover:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-55" aria-label="Cerrar" :disabled="guardando" @click="emit('cancelar')">
            ×
          </button>
        </header>

        <p class="my-2 mb-4 text-sm text-slate-500">La ficha quedará asignada a tu sector.</p>
        <div v-if="errorGeneral" class="my-3 rounded-lg bg-red-50 p-3 text-sm text-red-700" role="alert">{{ errorGeneral }}</div>

        <div v-if="cargandoCatalogos" class="py-4">
          <LoadingSpinner etiqueta="Cargando opciones…" />
        </div>
        <form v-else class="grid gap-4" @submit.prevent="guardar">
          <BaseInput
            id="personal-dni"
            label="DNI"
            :model-value="datos.dni"
            placeholder="7 u 8 dígitos"
            inputmode="numeric"
            required
            :disabled="guardando"
            :error="errores.dni"
            @update:model-value="actualizarCampo('dni', $event)"
            @blur="validarCampo('dni', normalizarDni(datos.dni))"
          />
          <BaseInput
            id="personal-nombre"
            label="Nombre"
            :model-value="datos.nombre"
            autocomplete="given-name"
            required
            :disabled="guardando"
            :error="errores.nombre"
            @update:model-value="actualizarCampo('nombre', $event)"
            @blur="validarCampo('nombre', normalizarTexto(datos.nombre))"
          />
          <BaseInput
            id="personal-apellido"
            label="Apellido"
            :model-value="datos.apellido"
            autocomplete="family-name"
            required
            :disabled="guardando"
            :error="errores.apellido"
            @update:model-value="actualizarCampo('apellido', $event)"
            @blur="validarCampo('apellido', normalizarTexto(datos.apellido))"
          />

          <div class="grid gap-1.5">
            <label class="text-sm font-semibold text-slate-900" for="personal-tipo-menu">Tipo de menú</label>
            <select
              id="personal-tipo-menu"
              class="min-h-11 rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-slate-900 focus:border-blue-600 focus:outline-3 focus:outline-blue-200 disabled:cursor-not-allowed disabled:opacity-55"
              :value="datos.tipo_menu_id"
              required
              :disabled="guardando"
              :aria-invalid="Boolean(errores.tipo_menu_id)"
              @change="actualizarCampo('tipo_menu_id', $event.target.value)"
              @blur="validarCampo('tipo_menu_id', datos.tipo_menu_id)"
            >
              <option value="" disabled>Seleccioná un tipo de menú</option>
              <option v-for="tipo in tiposMenu" :key="tipo.id" :value="String(tipo.id)">
                {{ tipo.nombre }}
              </option>
            </select>
            <p v-if="errores.tipo_menu_id" class="m-0 text-sm text-red-700">{{ errores.tipo_menu_id }}</p>
          </div>

          <footer class="mt-1 flex justify-end gap-2.5 max-[480px]:[&>button]:flex-1">
            <button type="button" class="min-h-11 rounded-md border border-slate-300 bg-white px-4 py-2 font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-55" :disabled="guardando" @click="emit('cancelar')">
              Cancelar
            </button>
            <button type="submit" class="min-h-11 rounded-md bg-blue-700 px-4 py-2 font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-55" :disabled="guardando || !tipoPersonalFijoId">
              {{ guardando ? 'Guardando…' : esEdicion ? 'Guardar cambios' : 'Crear ficha' }}
            </button>
          </footer>
        </form>
      </section>
    </div>
  </Teleport>
</template>
