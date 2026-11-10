<script setup>
import { onBeforeUnmount, onMounted } from 'vue'

/** Solicita confirmación explícita antes de ejecutar una acción irreversible. */
const props = defineProps({
  abierto: { type: Boolean, default: false },
  titulo: { type: String, default: '¿Confirmar operación?' },
  mensaje: { type: String, default: 'Esta acción no se puede deshacer.' },
  textoConfirmar: { type: String, default: 'Confirmar' },
  textoCancelar: { type: String, default: 'Cancelar' },
  peligroso: { type: Boolean, default: true },
  cargando: { type: Boolean, default: false },
})

const emit = defineEmits(['confirmar', 'cancelar'])

/** Cierra el diálogo con Escape cuando no hay una operación en curso. */
function manejarTecla(evento) {
  if (props.abierto && evento.key === 'Escape' && !props.cargando) emit('cancelar')
}

onMounted(() => window.addEventListener('keydown', manejarTecla))
onBeforeUnmount(() => window.removeEventListener('keydown', manejarTecla))
</script>

<template>
  <Teleport to="body">
    <div
      v-if="abierto"
      class="fixed inset-0 z-50 grid place-items-center bg-gray-900/60 p-4"
      @click.self="!cargando && emit('cancelar')"
    >
      <section
        class="w-full max-w-lg rounded-xl bg-white p-6 text-gray-800 shadow-2xl"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="modal-titulo"
        aria-describedby="modal-mensaje"
      >
        <h2 id="modal-titulo" class="m-0 text-xl font-bold text-gray-900">{{ titulo }}</h2>
        <p id="modal-mensaje" class="mt-3 mb-6 text-gray-600">
          <slot>{{ mensaje }}</slot>
        </p>
        <footer class="flex justify-end gap-3">
          <button
            type="button"
            class="min-h-10 cursor-pointer rounded-md border-0 bg-gray-200 px-3.5 py-2 font-bold text-gray-700 transition-colors hover:bg-gray-300 disabled:cursor-wait disabled:opacity-60"
            :disabled="cargando"
            @click="emit('cancelar')"
          >
            {{ textoCancelar }}
          </button>
          <button
            type="button"
            class="min-h-10 cursor-pointer rounded-md border-0 px-3.5 py-2 font-bold text-white transition-colors disabled:cursor-wait disabled:opacity-60"
            :class="peligroso ? 'bg-red-700 hover:bg-red-800' : 'bg-blue-700 hover:bg-blue-800'"
            :disabled="cargando"
            @click="emit('confirmar')"
          >
            {{ cargando ? 'Procesando…' : textoConfirmar }}
          </button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>
