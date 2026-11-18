<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'

/** Confirma la baja de un pedido con un diálogo modal que mantiene el foco. */
const props = defineProps({
  abierto: { type: Boolean, default: false },
  mensaje: { type: String, required: true },
  cargando: { type: Boolean, default: false },
})
const emit = defineEmits(['confirmar', 'cancelar'])
const dialogoRef = ref(null)
const cancelarRef = ref(null)
const botonEliminarRef = ref(null)

/** Mantiene el foco dentro de los dos botones del diálogo. */
function atraparFoco(evento) {
  if (evento.key !== 'Tab') return
  const controles = [cancelarRef.value, botonEliminarRef.value].filter((control) => control && !control.disabled)
  const primero = controles[0]
  const ultimo = controles.at(-1)
  if (evento.shiftKey && document.activeElement === primero) {
    evento.preventDefault()
    ultimo?.focus()
  } else if (!evento.shiftKey && document.activeElement === ultimo) {
    evento.preventDefault()
    primero?.focus()
  }
}

/** Cierra el modal solo cuando no hay una solicitud activa. */
function cerrar() {
  if (!props.cargando) emit('cancelar')
}

watch(() => props.abierto, async (abierto) => {
  await nextTick()
  if (abierto) {
    dialogoRef.value?.showModal()
    cancelarRef.value?.focus()
  } else if (dialogoRef.value?.open) {
    dialogoRef.value.close()
  }
})
onBeforeUnmount(() => {
  if (dialogoRef.value?.open) dialogoRef.value.close()
})
</script>

<template>
  <dialog
    v-if="abierto"
    ref="dialogoRef"
    class="m-auto w-[calc(100%-2rem)] max-w-lg rounded-2xl border border-slate-200 bg-white p-0 text-slate-900 shadow-2xl backdrop:bg-slate-900/60"
    aria-modal="true"
    aria-labelledby="titulo-dialogo-baja"
    aria-describedby="descripcion-dialogo-baja"
    @cancel="(evento) => { evento.preventDefault(); cerrar() }"
    @click="(evento) => { if (evento.target === dialogoRef.value) cerrar() }"
    @keydown="atraparFoco"
  >
    <section class="grid gap-5 p-6">
      <div class="grid gap-2">
        <h2 id="titulo-dialogo-baja" class="m-0 text-xl font-bold">Eliminar pedido</h2>
        <p id="descripcion-dialogo-baja" class="m-0 text-sm text-slate-700">{{ mensaje }}</p>
      </div>
      <div class="flex flex-wrap justify-end gap-3">
        <button ref="cancelarRef" type="button" :disabled="cargando" class="inline-flex min-h-11 cursor-pointer items-center justify-center rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60" @click="cerrar">Cancelar</button>
        <button ref="botonEliminarRef" type="button" :disabled="cargando" class="inline-flex min-h-11 cursor-pointer items-center justify-center rounded-lg bg-red-700 px-5 py-2.5 text-sm font-medium text-white hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-60" @click="emit('confirmar')">{{ cargando ? 'Eliminando…' : 'Eliminar pedido' }}</button>
      </div>
    </section>
  </dialog>
</template>
