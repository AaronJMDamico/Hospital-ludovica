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
    <div class="ficha-modal__fondo" @click.self="!guardando && emit('cancelar')">
      <section
        class="ficha-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="ficha-modal-titulo"
        @keydown.esc="!guardando && emit('cancelar')"
      >
        <header class="ficha-modal__cabecera">
          <h2 id="ficha-modal-titulo">{{ titulo }}</h2>
          <button type="button" class="ficha-modal__cerrar" aria-label="Cerrar" :disabled="guardando" @click="emit('cancelar')">
            ×
          </button>
        </header>

        <p class="ficha-modal__sector">La ficha quedará asignada a tu sector.</p>
        <div v-if="errorGeneral" class="ficha-modal__error" role="alert">{{ errorGeneral }}</div>

        <div v-if="cargandoCatalogos" class="ficha-modal__cargando">
          <LoadingSpinner etiqueta="Cargando opciones…" />
        </div>
        <form v-else class="ficha-modal__formulario" @submit.prevent="guardar">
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

          <div class="ficha-modal__campo">
            <label for="personal-tipo-menu">Tipo de menú</label>
            <select
              id="personal-tipo-menu"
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
            <p v-if="errores.tipo_menu_id" class="ficha-modal__error-campo">{{ errores.tipo_menu_id }}</p>
          </div>

          <footer class="ficha-modal__acciones">
            <button type="button" class="ficha-modal__cancelar" :disabled="guardando" @click="emit('cancelar')">
              Cancelar
            </button>
            <button type="submit" class="ficha-modal__guardar" :disabled="guardando || !tipoPersonalFijoId">
              {{ guardando ? 'Guardando…' : esEdicion ? 'Guardar cambios' : 'Crear ficha' }}
            </button>
          </footer>
        </form>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.ficha-modal__fondo { position: fixed; z-index: 60; inset: 0; display: grid; place-items: center; overflow-y: auto; background: rgb(15 23 42 / 60%); padding: 1rem; }
.ficha-modal { width: min(100%, 34rem); max-height: calc(100dvh - 2rem); overflow-y: auto; border-radius: .9rem; background: white; padding: 1.25rem; color: #0f172a; box-shadow: 0 20px 50px rgb(15 23 42 / 25%); }
.ficha-modal__cabecera { display: flex; align-items: center; justify-content: space-between; gap: 1rem; }
.ficha-modal__cabecera h2 { margin: 0; font-size: 1.3rem; }
.ficha-modal__cerrar { width: 2.5rem; height: 2.5rem; border: 0; border-radius: .45rem; background: #f1f5f9; color: #334155; font-size: 1.5rem; cursor: pointer; }
.ficha-modal__sector { margin: .5rem 0 1rem; color: #64748b; font-size: .9rem; }
.ficha-modal__formulario { display: grid; gap: 1rem; }
.ficha-modal__campo { display: grid; gap: .4rem; }
.ficha-modal__campo label { color: #0f172a; font-size: .875rem; font-weight: 600; }
.ficha-modal__campo select { min-height: 2.75rem; border: 1px solid #cbd5e1; border-radius: .5rem; background: #f8fafc; padding: .6rem .75rem; color: #0f172a; font: inherit; }
.ficha-modal__campo select:focus { outline: 3px solid #bfdbfe; border-color: #2563eb; }
.ficha-modal__error, .ficha-modal__error-campo { color: #b91c1c; font-size: .85rem; }
.ficha-modal__error { margin: .75rem 0; border-radius: .5rem; background: #fef2f2; padding: .75rem; }
.ficha-modal__error-campo { margin: 0; }
.ficha-modal__cargando { padding: 1rem 0; }
.ficha-modal__acciones { display: flex; justify-content: flex-end; gap: .65rem; margin-top: .25rem; }
.ficha-modal__acciones button { min-height: 2.75rem; border-radius: .45rem; padding: .55rem .9rem; font: inherit; font-weight: 650; cursor: pointer; }
.ficha-modal__cancelar { border: 1px solid #cbd5e1; background: white; color: #334155; }
.ficha-modal__guardar { border: 0; background: #1d4ed8; color: white; }
button:disabled, select:disabled { cursor: not-allowed; opacity: .55; }
@media (max-width: 480px) { .ficha-modal { padding: 1rem; } .ficha-modal__acciones button { flex: 1; } }
</style>
