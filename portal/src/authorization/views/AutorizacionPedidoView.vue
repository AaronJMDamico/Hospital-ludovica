<script setup>
/**
 * VISTA de revisión de un pedido. Solo compone: el estado y las reglas viven
 * en useAutorizacionPedido (controlador) y utils/autorizacion (modelo).
 */
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import BaseButton from '@/components/buttons/BaseButton.vue'
import BaseModal from '@/components/modal/BaseModal.vue'
import ModalRechazo from '../components/ModalRechazo.vue'
import ResumenTotales from '../components/ResumenTotales.vue'
import TablaSolicitudes from '../components/TablaSolicitudes.vue'
import { useAutorizacionPedido } from '../composables/useAutorizacionPedido.js'
import { ACCION, ESTADO, MODO } from '../utils/autorizacion'
import { formatearFecha } from '../utils/fechas'

// El id llega como prop desde el router (ver `props` de la ruta).
const props = defineProps({ id: { type: Number, required: true } })

const {
  pedido,
  decisiones,
  filtroComida,
  cargando,
  enviando,
  error,
  exito,
  modo,
  editable,
  comidas,
  visibles,
  cambios,
  totalesVista,
  puedeConfirmar,
  puedeRechazar,
  cargar,
  alternar,
  aplicarAccion,
  guardarAutorizacion,
  rechazar,
} = useAutorizacionPedido(() => props.id)

// `immediate` reemplaza a onMounted y además recarga si cambia el :id de la ruta.
watch(() => props.id, cargar, { immediate: true })

const modalConfirmar = ref(false)
const modalRechazo = ref(false)

/** Cierra el modal siempre al terminar: si falló, el error queda en pantalla. */
async function confirmarAutorizacion() {
  await guardarAutorizacion()
  modalConfirmar.value = false
}
async function confirmarRechazo(motivo) {
  await rechazar(motivo)
  modalRechazo.value = false
}

const hayConflicto = computed(() => error.value?.status === 409)
// El 400 de la API trae la lista de datos inválidos en `detalles`.
const detallesError = computed(() => {
  const detalles = error.value?.detalles
  if (Array.isArray(detalles)) return detalles
  if (detalles && typeof detalles === 'object') {
    return Object.entries(detalles).map(
      ([clave, valor]) => `${clave}: ${Array.isArray(valor) ? valor.join(', ') : String(valor)}`,
    )
  }
  return []
})
const motivoRechazo = computed(() => pedido.value?.resolucion?.motivo_rechazo)
const esPendiente = computed(() => pedido.value?.estado === ESTADO.CONFIRMADO)

const BOTON_ACCION =
  'min-h-11 cursor-pointer rounded-lg border border-[#1d4ed8] bg-white px-4 font-bold text-[#1d4ed8] focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#93c5fd] disabled:cursor-not-allowed disabled:border-[#d1d5db] disabled:text-[#9ca3af]'
</script>

<template>
  <section class="grid gap-4" aria-labelledby="titulo-pedido">
    <RouterLink
      :to="{ name: 'alimentacion-pendientes' }"
      class="inline-flex min-h-11 items-center font-bold text-[#1d4ed8]"
    >
      ‹ Volver a los pedidos
    </RouterLink>

    <p
      v-if="cargando && !pedido"
      class="m-0 rounded-xl bg-white p-6 text-center text-[#374151]"
      role="status"
    >
      Cargando pedido…
    </p>

    <!-- Errores: 400/403/404/409/500/red con el componente común del portal. -->
    <ApiErrorNotice
      :error="error"
      :accion-reintentar="cargar"
      titulo-conflicto="El pedido cambió mientras lo revisabas"
    />
    <ul v-if="detallesError.length" class="m-0 list-disc pl-6 text-sm text-red-800">
      <li v-for="d in detallesError" :key="d">{{ d }}</li>
    </ul>
    <!-- Consigna (409): informar y recargar. La recarga ya se hizo en el controlador. -->
    <BaseAlert v-if="hayConflicto && pedido" variant="warning">
      Recargamos el pedido con los datos actuales. Revísalo antes de volver a confirmar: tus cambios
      sin guardar se descartaron.
    </BaseAlert>
    <BaseAlert v-if="exito" variant="success">{{ exito }}</BaseAlert>

    <template v-if="pedido">
      <header class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 id="titulo-pedido" class="m-0 text-[length:clamp(1.5rem,4vw,2rem)]">
            {{ pedido.sector.nombre }} · {{ formatearFecha(pedido.fecha) }}
          </h1>
          <p class="m-0 mt-1 text-[#4b5563]">
            Estado: <strong>{{ esPendiente ? 'Pendiente de autorización' : pedido.estado }}</strong>
          </p>
        </div>
        <span
          v-if="pedido.solo_lectura"
          class="rounded-full border border-dashed border-[#6b7280] px-2.5 py-1 text-[0.8125rem] font-bold text-[#374151]"
        >
          Solo lectura
        </span>
      </header>

      <!-- Avisos según el modo, con la regla de la consigna que lo explica. -->
      <BaseAlert v-if="pedido.solo_lectura" variant="info">
        Pedido de un día anterior: no se puede autorizar, corregir ni rechazar.
      </BaseAlert>
      <BaseAlert v-else-if="pedido.tiene_entregas" variant="info">
        Este pedido ya tiene comidas entregadas y no puede corregirse.
      </BaseAlert>
      <BaseAlert
        v-else-if="pedido.estado === ESTADO.RECHAZADO"
        variant="error"
        title="Pedido rechazado"
      >
        <p class="m-0">Motivo: {{ motivoRechazo || 'no informado' }}</p>
      </BaseAlert>
      <BaseAlert v-else-if="modo === MODO.CORRECCION" variant="info">
        Pedido ya autorizado. Puedes corregirlo mientras ninguna comida se haya entregado; las
        cantidades pedidas no se modifican.
      </BaseAlert>

      <ResumenTotales
        :totales-servidor="pedido.totales"
        :vista="totalesVista"
        :mostrar-vista="editable"
      />

      <!-- Filtro por comida y acciones rápidas: solo si el pedido es editable. -->
      <div v-if="editable" class="flex flex-wrap items-end gap-3">
        <div>
          <label for="filtro-comida" class="block text-sm font-medium text-gray-900"
            >Filtrar por comida</label
          >
          <select
            id="filtro-comida"
            v-model="filtroComida"
            class="min-h-11 rounded-lg border border-gray-300 bg-gray-50 px-2.5 text-sm"
          >
            <option value="">Todas las comidas</option>
            <option v-for="c in comidas" :key="c" :value="c">{{ c }}</option>
          </select>
        </div>
        <button
          type="button"
          :class="BOTON_ACCION"
          :disabled="enviando"
          @click="aplicarAccion(ACCION.REGULARES)"
        >
          Autorizar solo regulares
        </button>
        <button
          type="button"
          :class="BOTON_ACCION"
          :disabled="enviando"
          @click="aplicarAccion(ACCION.TODAS)"
        >
          Autorizar {{ filtroComida ? filtroComida.toLowerCase() : 'pedido completo' }}
        </button>
        <button
          type="button"
          :class="BOTON_ACCION"
          :disabled="enviando"
          @click="aplicarAccion(ACCION.NINGUNA)"
        >
          No autorizar ninguna
        </button>
      </div>

      <TablaSolicitudes
        :solicitudes="visibles"
        :decisiones="decisiones"
        :editable="editable"
        :deshabilitado="enviando"
        :pendiente="esPendiente"
        @alternar="alternar"
      />
      <p v-if="visibles.length === 0" class="m-0 text-center text-[#374151]" role="status">
        No hay solicitudes para el filtro elegido.
      </p>

      <div v-if="editable" class="flex flex-wrap items-center justify-end gap-3">
        <span
          v-if="modo === MODO.CORRECCION"
          class="mr-auto text-sm text-[#4b5563]"
          aria-live="polite"
        >
          {{ cambios }} {{ cambios === 1 ? 'cambio' : 'cambios' }} sin guardar
        </span>
        <BaseButton
          v-if="puedeRechazar"
          class="min-h-11"
          variant="danger"
          :disabled="enviando"
          @click="modalRechazo = true"
        >
          Rechazar pedido
        </BaseButton>
        <BaseButton class="min-h-11" :disabled="!puedeConfirmar" @click="modalConfirmar = true">
          {{ modo === MODO.CORRECCION ? 'Guardar corrección' : 'Confirmar autorización' }}
        </BaseButton>
      </div>
    </template>

    <!-- Confirmación previa (consigna): muestra pedidas vs. lo que quedaría autorizado. -->
    <BaseModal
      :open="modalConfirmar"
      :title="modo === MODO.CORRECCION ? 'Confirmar corrección' : 'Confirmar autorización'"
      role="alertdialog"
      :persistent="enviando"
      :show-close-button="false"
      @close="modalConfirmar = false"
    >
      <dl class="my-4 grid grid-cols-2 gap-3">
        <div>
          <dt class="text-[0.8125rem] text-[#4b5563]">Pedidas</dt>
          <dd class="m-0 text-2xl font-bold">{{ totalesVista.total.pedidas }}</dd>
        </div>
        <div>
          <dt class="text-[0.8125rem] text-[#4b5563]">Quedarían autorizadas</dt>
          <dd class="m-0 text-2xl font-bold text-[#1d4ed8]">
            {{ totalesVista.total.autorizadas }}
          </dd>
        </div>
        <div>
          <dt class="text-[0.8125rem] text-[#4b5563]">No autorizadas</dt>
          <dd class="m-0 text-xl font-bold">
            {{ totalesVista.total.pedidas - totalesVista.total.autorizadas }}
          </dd>
        </div>
        <div>
          <dt class="text-[0.8125rem] text-[#4b5563]">Excepciones autorizadas</dt>
          <dd class="m-0 text-xl font-bold">{{ totalesVista.total.excepcionesAutorizadas }}</dd>
        </div>
      </dl>
      <p class="m-0 text-sm text-slate-600">
        Las cantidades pedidas no se modifican.
        <template v-if="modo === MODO.CORRECCION"
          >La corrección queda registrada con tu usuario, fecha y hora.</template
        >
      </p>
      <template #footer>
        <BaseButton
          class="min-h-11"
          variant="secondary"
          :disabled="enviando"
          @click="modalConfirmar = false"
          >Cancelar</BaseButton
        >
        <BaseButton
          class="min-h-11"
          :loading="enviando"
          loading-text="Guardando…"
          @click="confirmarAutorizacion"
          >Confirmar</BaseButton
        >
      </template>
    </BaseModal>

    <ModalRechazo
      :abierto="modalRechazo"
      :enviando="enviando"
      @cancelar="modalRechazo = false"
      @confirmar="confirmarRechazo"
    />
  </section>
</template>
