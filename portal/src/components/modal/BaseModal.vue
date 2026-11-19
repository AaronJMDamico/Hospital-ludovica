<script setup>
/**
 * Componente contenedor base para diálogos modales del portal.
 *
 * Encapsula el ``Teleport`` al ``body``, el fondo superpuesto, el cierre con ``Escape``
 * o clic fuera de la caja, y las ranuras de cabecera, cuerpo y pie.
 */
import { computed, onBeforeUnmount, onMounted } from 'vue'

const props = defineProps({
  /** Controla si el modal se encuentra visible. */
  open: {
    type: Boolean,
    default: false,
  },
  /** Título principal en la cabecera (si no se usa el slot #header). */
  title: {
    type: String,
    default: '',
  },
  /** Subtítulo opcional debajo del título. */
  subtitle: {
    type: String,
    default: '',
  },
  /** Etiqueta superior opcional (badge). */
  badge: {
    type: String,
    default: '',
  },
  /** Tamaño máximo del contenedor: 'md' | 'lg' | '2xl' | '4xl'. */
  maxWidth: {
    type: String,
    default: 'lg',
  },
  /** Si es true, impide cerrar el modal con Escape, clic en el fondo o botón ✕. */
  persistent: {
    type: Boolean,
    default: false,
  },
  /** Muestra el botón ✕ en la esquina superior derecha cuando hay cabecera. */
  showCloseButton: {
    type: Boolean,
    default: true,
  },
  /** Rol ARIA del contenedor ('dialog' o 'alertdialog'). */
  role: {
    type: String,
    default: 'dialog',
  },
})

const emit = defineEmits(['close'])

const CLASES_ANCHO = {
  md: 'max-w-md',
  lg: 'max-w-lg',
  '2xl': 'max-w-2xl',
  '4xl': 'max-w-4xl',
}

const claseAncho = computed(() => CLASES_ANCHO[props.maxWidth] ?? CLASES_ANCHO.lg)

/** Solicita cerrar el modal siempre que no esté bloqueado por una acción en curso. */
function intentarCerrar() {
  if (!props.persistent) {
    emit('close')
  }
}

/** Escucha la tecla Escape para cerrar el modal activo. */
function manejarTecla(evento) {
  if (props.open && evento.key === 'Escape' && !props.persistent) {
    emit('close')
  }
}

onMounted(() => window.addEventListener('keydown', manejarTecla))
onBeforeUnmount(() => window.removeEventListener('keydown', manejarTecla))
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-slate-900/60 p-4"
      @click.self="intentarCerrar"
    >
      <section
        class="flex max-h-[90dvh] w-full flex-col rounded-2xl border border-slate-200 bg-white p-6 text-slate-900 shadow-2xl"
        :class="claseAncho"
        :role="role"
        aria-modal="true"
      >
        <!-- Cabecera opcional (por props o slot #header) -->
        <slot name="header">
          <header
            v-if="title || badge"
            class="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4"
          >
            <div>
              <span
                v-if="badge"
                class="inline-flex items-center rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-bold text-blue-700"
              >
                {{ badge }}
              </span>
              <h2 v-if="title" class="mt-1 text-xl font-extrabold text-slate-900">
                {{ title }}
              </h2>
              <p v-if="subtitle" class="mt-0.5 text-sm text-slate-600">
                {{ subtitle }}
              </p>
            </div>

            <div class="flex items-center gap-2">
              <slot name="header-actions" />
              <button
                v-if="showCloseButton"
                type="button"
                class="min-h-11 min-w-11 cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-sm font-bold text-slate-600 transition-colors hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
                :disabled="persistent"
                aria-label="Cerrar ventana"
                @click="intentarCerrar"
              >
                ✕
              </button>
            </div>
          </header>
        </slot>

        <!-- Cuerpo principal con scroll interno si hace falta -->
        <div class="flex-1 overflow-y-auto pr-0.5">
          <slot />
        </div>

        <!-- Pie opcional -->
        <footer
          v-if="$slots.footer"
          class="mt-5 flex flex-wrap items-center justify-end gap-3 border-t border-slate-200 pt-4"
        >
          <slot name="footer" />
        </footer>
      </section>
    </div>
  </Teleport>
</template>
