<script setup>
/**
 * VISTA: modal de rechazo con motivo obligatorio. Valida en el cliente (mejora
 * la experiencia; el backend vuelve a validar con validar_motivo_obligatorio) y
 * actúa además como la confirmación que exige la consigna para rechazar.
 */
import { ref, watch } from 'vue'
import BaseButton from '@/components/buttons/BaseButton.vue'
import BaseModal from '@/components/modal/BaseModal.vue' // ← ruta asumida, verificar
import { requerido, validar } from '@/services/validators'

const MAX_MOTIVO = 255 // mismo límite que MAX_MOTIVO del backend

const props = defineProps({
  abierto: { type: Boolean, default: false },
  enviando: { type: Boolean, default: false },
})
const emit = defineEmits(['cancelar', 'confirmar'])

const motivo = ref('')
const errorMotivo = ref('')

// Reutiliza las reglas de services/validators.js en lugar de duplicarlas.
const reglas = [
  requerido,
  (v) => (String(v).trim().length > MAX_MOTIVO ? `Máximo ${MAX_MOTIVO} caracteres.` : ''),
]

// Cada vez que se abre, el modal arranca limpio.
watch(() => props.abierto, (abierto) => {
  if (abierto) { motivo.value = ''; errorMotivo.value = '' }
})

function confirmar() {
  errorMotivo.value = validar(motivo.value, reglas)
  if (errorMotivo.value) return // no se envía sin motivo
  emit('confirmar', motivo.value.trim())
}
</script>

<template>
  <BaseModal
    :open="abierto"
    title="Rechazar pedido completo"
    role="alertdialog"
    :persistent="enviando"
    :show-close-button="false"
    @close="emit('cancelar')"
  >
    <p class="mt-3 text-sm text-slate-600">
      Se rechazará el pedido completo y no podrá autorizarse luego. Indica el motivo
      para que el Jefe de Servicio lo vea.
    </p>
    <label for="motivo-rechazo" class="mt-3 block text-sm font-medium text-gray-900">
      Motivo del rechazo (obligatorio)
    </label>
    <textarea
      id="motivo-rechazo"
      v-model="motivo"
      rows="4"
      :maxlength="MAX_MOTIVO + 50"
      :aria-invalid="Boolean(errorMotivo)"
      :disabled="enviando"
      class="mt-1 block w-full rounded-lg border bg-gray-50 p-2.5 text-sm text-gray-900 focus:ring-2"
      :class="errorMotivo ? 'border-red-400 focus:ring-red-500' : 'border-gray-300 focus:ring-blue-500'"
      @input="errorMotivo = ''"
    />
    <p v-if="errorMotivo" class="mt-1 text-xs text-red-600" role="alert">{{ errorMotivo }}</p>
    <p class="mt-1 text-xs text-gray-500">{{ motivo.trim().length }}/{{ MAX_MOTIVO }}</p>

    <template #footer>
      <BaseButton class="min-h-11" variant="secondary" :disabled="enviando" @click="emit('cancelar')">
        Cancelar
      </BaseButton>
      <!-- `loading` bloquea el botón mientras la solicitud está en curso. -->
      <BaseButton class="min-h-11" variant="danger" :loading="enviando" loading-text="Rechazando…" @click="confirmar">
        Rechazar pedido
      </BaseButton>
    </template>
  </BaseModal>
</template>
