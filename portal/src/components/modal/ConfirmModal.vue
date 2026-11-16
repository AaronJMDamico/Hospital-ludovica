<script setup>
import BaseButton from '@/components/buttons/BaseButton.vue'
import BaseModal from './BaseModal.vue'

/** Solicita confirmación explícita antes de ejecutar una acción irreversible. */
defineProps({
  abierto: { type: Boolean, default: false },
  titulo: { type: String, default: '¿Confirmar operación?' },
  mensaje: { type: String, default: 'Esta acción no se puede deshacer.' },
  textoConfirmar: { type: String, default: 'Confirmar' },
  textoCancelar: { type: String, default: 'Cancelar' },
  peligroso: { type: Boolean, default: true },
  cargando: { type: Boolean, default: false },
})

const emit = defineEmits(['confirmar', 'cancelar'])
</script>

<template>
  <BaseModal
    :open="abierto"
    :title="titulo"
    max-width="lg"
    role="alertdialog"
    :persistent="cargando"
    :show-close-button="false"
    @close="emit('cancelar')"
  >
    <p class="mt-3 mb-1 text-sm text-slate-600">
      <slot>{{ mensaje }}</slot>
    </p>

    <template #footer>
      <BaseButton variant="secondary" :disabled="cargando" @click="emit('cancelar')">
        {{ textoCancelar }}
      </BaseButton>
      <BaseButton
        :variant="peligroso ? 'danger' : 'primary'"
        :loading="cargando"
        loading-text="Procesando…"
        @click="emit('confirmar')"
      >
        {{ textoConfirmar }}
      </BaseButton>
    </template>
  </BaseModal>
</template>
