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
    <div v-if="abierto" class="modal-fondo" @click.self="!cargando && emit('cancelar')">
      <section class="modal" role="alertdialog" aria-modal="true" aria-labelledby="modal-titulo" aria-describedby="modal-mensaje">
        <h2 id="modal-titulo">{{ titulo }}</h2>
        <p id="modal-mensaje"><slot>{{ mensaje }}</slot></p>
        <footer>
          <button type="button" class="boton-secundario" :disabled="cargando" @click="emit('cancelar')">
            {{ textoCancelar }}
          </button>
          <button type="button" :class="peligroso ? 'boton-peligro' : 'boton-primario'" :disabled="cargando" @click="emit('confirmar')">
            {{ cargando ? 'Procesando…' : textoConfirmar }}
          </button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.modal-fondo { position: fixed; z-index: 1000; inset: 0; display: grid; place-items: center; padding: 1rem; background: rgb(17 24 39 / 60%); }
.modal { width: min(100%, 30rem); padding: 1.5rem; border-radius: 0.75rem; background: white; color: #1f2937; box-shadow: 0 20px 40px rgb(0 0 0 / 20%); }
.modal h2 { margin: 0; font-size: 1.25rem; }
.modal p { margin: 0.75rem 0 1.5rem; color: #4b5563; }
.modal footer { display: flex; justify-content: flex-end; gap: 0.75rem; }
button { min-height: 2.5rem; padding: 0.55rem 0.9rem; border: 0; border-radius: 0.375rem; color: white; font: inherit; font-weight: 700; cursor: pointer; }
button:disabled { cursor: wait; opacity: 0.6; }
.boton-secundario { color: #374151; background: #e5e7eb; }
.boton-peligro { background: #b91c1c; }
.boton-primario { background: #1d4ed8; }
</style>
