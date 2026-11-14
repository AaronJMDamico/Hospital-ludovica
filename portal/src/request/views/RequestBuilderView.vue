<script setup>
/** Presenta el borrador de comidas del sector y permite incorporar Residentes. */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import { COMIDAS_PEDIDO } from '@/request/constants'
import { formatearFecha, obtenerDiaSemanaCorto } from '@/request/dates'
import { useAuthStore } from '@/stores/auth'
import { useConfigurationStore } from '@/stores/configuration'
import { useRequestStore } from '@/stores/request'

const requestStore = useRequestStore()
const authStore = useAuthStore()
const configurationStore = useConfigurationStore()
const comidas = COMIDAS_PEDIDO
const textoBusqueda = ref('')
const debounceMs = 350
let temporizadorBusqueda = null
let temporizadorReloj = null

const residentesAgregadosIds = computed(
  () => new Set(requestStore.residentesAgregados.map((persona) => persona.id)),
)
const sectorNombre = computed(() => authStore.usuario?.sector?.nombre ?? '')
const mensajeResultado = computed(() => {
  const respuesta = requestStore.ultimaRespuesta
  if (!respuesta) return ''
  const fechas = (respuesta.items ?? []).map((pedido) => formatearFecha(pedido.fecha_pedido))
  return `Se registraron ${respuesta.total ?? fechas.length} pedidos${fechas.length ? `: ${fechas.join(', ')}` : ''}.`
})
const fechaLimiteTexto = computed(() => {
  const limite = requestStore.limiteFechaInicio
  if (!limite) return ''
  const fecha = `${String(limite.getDate()).padStart(2, '0')}/${String(limite.getMonth() + 1).padStart(2, '0')}/${limite.getFullYear()}`
  const hora = `${String(limite.getHours()).padStart(2, '0')}:${String(limite.getMinutes()).padStart(2, '0')}`
  return `Podés cargar este pedido hasta el ${fecha} a las ${hora}.`
})
const fechasErrorCorte = computed(() => {
  if (requestStore.errorEnvio?.status !== 400) return []
  return requestStore.errorEnvio.detalles?.fechas ?? []
})

/** Devuelve el nombre que se muestra en filas y etiquetas de controles. */
function nombreCompleto(persona) {
  return `${persona.apellido}, ${persona.nombre}`
}

/** Convierte el nombre canónico de una comida en un fragmento de id HTML. */
function idComida(comida) {
  return comida.toLocaleLowerCase('es-AR')
}

/** Ejecuta una búsqueda paginada usando el texto que está en el único campo. */
function cambiarPaginaResidentes(pagina) {
  return requestStore.buscarResidentes(textoBusqueda.value, pagina)
}

/** Confirma la carga y borra el texto local de búsqueda si tuvo éxito. */
async function confirmarPedido() {
  const respuesta = await requestStore.confirmarPedido()
  if (respuesta) textoBusqueda.value = ''
}

watch(textoBusqueda, (valor) => {
  if (temporizadorBusqueda) clearTimeout(temporizadorBusqueda)
  requestStore.limpiarBusquedaResidentes()
  if (!valor.trim()) return
  temporizadorBusqueda = setTimeout(() => {
    void requestStore.buscarResidentes(valor, 1)
  }, debounceMs)
})

onMounted(() => {
  requestStore.actualizarAhora()
  void requestStore.cargarDatosIniciales()
  temporizadorReloj = setInterval(() => requestStore.actualizarAhora(), 45000)
})

onUnmounted(() => {
  if (temporizadorBusqueda) clearTimeout(temporizadorBusqueda)
  if (temporizadorReloj) clearInterval(temporizadorReloj)
  requestStore.limpiarBusquedaResidentes()
})
</script>

<template>
  <section class="mx-auto grid w-full max-w-[90rem] gap-5 sm:gap-6" aria-labelledby="titulo-carga-pedidos">
    <header class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
      <div class="flex flex-col gap-4 min-[768px]:flex-row min-[768px]:items-center min-[768px]:justify-between">
        <div>
          <p class="mb-1 text-sm font-semibold uppercase tracking-wide text-blue-800">Jefe de Servicio</p>
          <h1 id="titulo-carga-pedidos" class="text-2xl font-bold text-slate-950 sm:text-3xl">
            Carga de pedidos
          </h1>
          <p class="mt-2 text-sm text-slate-600">
            Seleccioná las comidas de cada persona del sector. El sector se toma de tu sesión.
          </p>
        </div>
        <span
          v-if="requestStore.sectorId"
          class="inline-flex w-fit items-center rounded-full border border-blue-200 bg-blue-50 px-3.5 py-2 text-sm font-semibold text-blue-900"
        >
          Sector: {{ sectorNombre }}
        </span>
      </div>
    </header>

    <section class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="titulo-residentes">
      <div>
        <h2 id="titulo-residentes" class="text-xl font-bold text-slate-950">Agregar Residentes</h2>
        <p id="ayuda-busqueda-residentes" class="mt-1 text-sm text-slate-700">
          Buscá por DNI o por nombre y apellido. Los Residentes se incorporan al borrador, no se crean ni modifican.
        </p>
      </div>

      <div class="grid gap-1.5">
        <label for="busqueda-residentes" class="text-sm font-semibold text-slate-900">
          DNI o nombre y apellido
        </label>
        <div class="relative">
          <svg
            class="pointer-events-none absolute left-3.5 top-1/2 size-5 -translate-y-1/2 text-slate-500"
            xmlns="http://www.w3.org/2000/svg"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            aria-hidden="true"
          >
            <circle cx="10.8" cy="10.8" r="6.8" />
            <path stroke-linecap="round" d="m16 16 4.2 4.2" />
          </svg>
          <input
            id="busqueda-residentes"
            v-model="textoBusqueda"
            type="search"
            inputmode="search"
            autocomplete="off"
            placeholder="Ej.: 30111222 o Ana Pérez"
            aria-describedby="ayuda-busqueda-residentes error-validacion-residentes"
            :aria-invalid="Boolean(requestStore.errorValidacionBusqueda)"
            :disabled="requestStore.cargandoTiposPersonal"
            class="min-h-12 w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-11 pr-3.5 text-base text-slate-950 placeholder:text-slate-500 transition-colors duration-150 focus-visible:border-blue-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 motion-reduce:transition-none disabled:cursor-not-allowed disabled:bg-slate-100"
          />
        </div>
        <p
          v-if="requestStore.errorValidacionBusqueda"
          id="error-validacion-residentes"
          class="text-sm font-medium text-red-800"
          role="alert"
        >
          {{ requestStore.errorValidacionBusqueda }}
        </p>
        <span v-else id="error-validacion-residentes" class="sr-only">Sin errores de validación.</span>
      </div>

      <ApiErrorNotice
        v-if="requestStore.errorTiposPersonal || requestStore.errorBusquedaResidentes"
        :error="requestStore.errorTiposPersonal || requestStore.errorBusquedaResidentes"
        :accion-reintentar="requestStore.cargarDatosIniciales"
        siempre-reintentar
      />

      <div v-if="requestStore.cargandoBusquedaResidentes" class="py-2">
        <LoadingSpinner etiqueta="Buscando Residentes…" />
      </div>

      <div
        v-else-if="requestStore.residentesEncontrados.length"
        class="grid gap-3 min-[768px]:grid-cols-2"
        aria-live="polite"
      >
        <article
          v-for="persona in requestStore.residentesEncontrados"
          :key="persona.id"
          class="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 transition-colors duration-150 hover:border-slate-300 hover:bg-white motion-reduce:transition-none sm:flex-row sm:items-center"
        >
          <div class="min-w-0">
            <h3 class="font-semibold text-slate-950">{{ nombreCompleto(persona) }}</h3>
            <p class="mt-0.5 text-sm text-slate-700">DNI: {{ persona.dni }}</p>
            <p class="text-sm text-slate-700">
              Menú:
              <span class="inline-flex rounded-full bg-slate-200 px-2.5 py-1 font-medium text-slate-800">
                {{ persona.tipo_menu?.nombre ?? 'Sin tipo de menú' }}
              </span>
            </p>
          </div>
          <button
            type="button"
            class="min-h-11 shrink-0 cursor-pointer rounded-xl border px-4 py-2.5 text-sm font-semibold transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-60"
            :class="residentesAgregadosIds.has(persona.id)
              ? 'border-slate-400 bg-white text-slate-800 hover:bg-slate-100'
              : 'border-blue-800 bg-blue-800 text-white hover:bg-blue-900'"
            :disabled="requestStore.haySolicitudEnCurso || !persona.activo"
            :aria-label="residentesAgregadosIds.has(persona.id)
              ? `Quitar a ${nombreCompleto(persona)} del pedido`
              : `Agregar a ${nombreCompleto(persona)} al pedido`"
            @click="residentesAgregadosIds.has(persona.id)
              ? requestStore.quitarResidente(persona.id)
              : requestStore.agregarResidente(persona)"
          >
            {{ residentesAgregadosIds.has(persona.id) ? 'Quitar del pedido' : 'Agregar al pedido' }}
          </button>
        </article>
      </div>

      <EmptyState
        v-else-if="requestStore.busquedaResidentesRealizada && !requestStore.errorValidacionBusqueda && !requestStore.errorBusquedaResidentes"
        titulo="No se encontraron residentes"
        descripcion="Probá con otro DNI, nombre o apellido."
      />

      <div
        v-if="requestStore.paginasResidentes > 1 && !requestStore.cargandoBusquedaResidentes"
        class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4"
        aria-label="Paginación de resultados de Residentes"
      >
        <p class="text-sm text-slate-700">
          Página {{ requestStore.paginaResidentes }} de {{ requestStore.paginasResidentes }}
          · {{ requestStore.totalResidentes }} resultados
        </p>
        <div class="flex gap-2">
          <button
            type="button"
            class="min-h-11 cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 transition-colors duration-150 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
            :disabled="requestStore.haySolicitudEnCurso || requestStore.paginaResidentes <= 1"
            @click="cambiarPaginaResidentes(requestStore.paginaResidentes - 1)"
          >
            Anterior
          </button>
          <button
            type="button"
            class="min-h-11 cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 transition-colors duration-150 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
            :disabled="requestStore.haySolicitudEnCurso || requestStore.paginaResidentes >= requestStore.paginasResidentes"
            @click="cambiarPaginaResidentes(requestStore.paginaResidentes + 1)"
          >
            Siguiente
          </button>
        </div>
      </div>
    </section>

    <section class="grid gap-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="titulo-borrador">
      <div class="flex flex-col gap-4 border-b border-slate-200 pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex flex-wrap items-center gap-3">
          <h2 id="titulo-borrador" class="text-xl font-bold text-slate-950">Personas del pedido en construcción</h2>
          <span class="inline-flex rounded-full bg-slate-100 px-2.5 py-1 text-sm font-semibold text-slate-700">
            {{ requestStore.solicitudesOrdenadas.length }} comidas seleccionadas
          </span>
        </div>
        <button
          type="button"
          class="min-h-11 w-fit cursor-pointer rounded-xl border border-red-800 bg-white px-4 py-2.5 text-sm font-semibold text-red-900 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="requestStore.haySolicitudEnCurso || requestStore.solicitudesOrdenadas.length === 0"
          @click="requestStore.limpiarSeleccion()"
        >
          Limpiar selección
        </button>
      </div>

      <div v-if="requestStore.cargandoPersonal" class="py-4">
        <LoadingSpinner etiqueta="Cargando el personal activo de tu sector…" />
      </div>

      <ApiErrorNotice
        v-else-if="requestStore.errorPersonal"
        :error="requestStore.errorPersonal"
        :accion-reintentar="requestStore.cargarPersonalDelSector"
        siempre-reintentar
      />

      <EmptyState
        v-else-if="requestStore.personasDelBorrador.length === 0"
        titulo="No hay personal activo asignado a tu sector"
        descripcion="Cuando agregues Residentes, también aparecerán en este borrador."
      />

      <template v-else>
        <div class="flex flex-wrap items-center gap-2.5 sm:gap-3" aria-label="Acciones masivas por comida">
          <span class="basis-full text-sm font-semibold text-slate-800 sm:basis-auto">Seleccionar para todos</span>
          <button
            v-for="comida in comidas"
            :key="comida"
            type="button"
            class="min-h-11 cursor-pointer rounded-full border px-4 py-2 text-sm font-semibold transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
            :class="requestStore.personasDelBorrador.length > 0 && requestStore.personasDelBorrador.every((persona) => requestStore.tieneSeleccion(persona.id, comida))
              ? 'border-blue-800 bg-blue-800 text-white hover:bg-blue-900'
              : 'border-blue-300 bg-blue-50 text-blue-900 hover:border-blue-500 hover:bg-blue-100'"
            :disabled="requestStore.haySolicitudEnCurso || requestStore.personasDelBorrador.length === 0"
            :aria-pressed="requestStore.personasDelBorrador.length > 0 && requestStore.personasDelBorrador.every((persona) => requestStore.tieneSeleccion(persona.id, comida))"
            :aria-label="`${requestStore.personasDelBorrador.length > 0 && requestStore.personasDelBorrador.every((persona) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar de todos' : 'Seleccionar para todos'}: ${comida}`"
            @click="requestStore.alternarComidaParaTodosDelBorrador(comida)"
          >
            {{ comida }}
          </button>
        </div>

        <div class="hidden overflow-hidden rounded-xl border border-slate-200 lg:block">
          <table class="w-full border-collapse text-left text-sm">
            <thead class="bg-slate-50 text-sm uppercase tracking-wide text-slate-700">
              <tr>
                <th scope="col" class="border-b border-slate-200 px-3 py-3 font-bold">Apellido y nombre</th>
                <th scope="col" class="border-b border-slate-200 px-3 py-3 font-bold">DNI</th>
                <th scope="col" class="border-b border-slate-200 px-3 py-3 font-bold">Tipo de personal</th>
                <th scope="col" class="border-b border-slate-200 px-3 py-3 font-bold">Tipo de menú</th>
                <th v-for="comida in comidas" :key="comida" scope="col" class="border-b border-slate-200 px-3 py-3 text-center font-bold">
                  {{ comida }}
                </th>
                <th scope="col" class="border-b border-slate-200 px-3 py-3 text-center font-bold">Acciones</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-200">
              <tr
                v-for="persona in requestStore.personasDelBorrador"
                :key="persona.id"
                class="align-middle transition-colors duration-150 hover:bg-blue-50/70 motion-reduce:transition-none"
                :class="comidas.some((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'bg-blue-50/40' : 'bg-white even:bg-slate-50'"
              >
                <th scope="row" class="whitespace-nowrap px-3 py-4 font-semibold text-slate-950">
                  {{ nombreCompleto(persona) }}
                </th>
                <td class="whitespace-nowrap px-3 py-4 text-slate-800">{{ persona.dni }}</td>
                <td class="whitespace-nowrap px-3 py-4 capitalize text-slate-800">{{ persona.tipo_personal?.nombre }}</td>
                <td class="whitespace-nowrap px-3 py-4">
                  <span class="inline-flex rounded-full bg-slate-100 px-2.5 py-1 font-medium text-slate-800">
                    {{ persona.tipo_menu?.nombre ?? 'Sin tipo de menú' }}
                  </span>
                </td>
                <td v-for="comida in comidas" :key="comida" class="px-3 py-3 text-center">
                  <label
                    class="inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg focus-within:outline-2 focus-within:outline-offset-1 focus-within:outline-blue-700"
                    :class="requestStore.haySolicitudEnCurso ? 'cursor-not-allowed' : 'cursor-pointer'"
                    :for="`tabla-comida-${persona.id}-${idComida(comida)}`"
                  >
                    <input
                      :id="`tabla-comida-${persona.id}-${idComida(comida)}`"
                      type="checkbox"
                      class="size-5 cursor-pointer accent-blue-800 disabled:cursor-not-allowed"
                      :checked="requestStore.tieneSeleccion(persona.id, comida)"
                      :disabled="requestStore.haySolicitudEnCurso"
                      :aria-label="`${nombreCompleto(persona)}: ${comida}`"
                      @change="requestStore.alternarComida(persona.id, comida)"
                    />
                    <span class="sr-only">{{ nombreCompleto(persona) }}: {{ comida }}</span>
                  </label>
                </td>
                <td class="px-3 py-3 text-center">
                  <div class="flex flex-col items-center gap-1">
                    <button
                      type="button"
                      class="min-h-11 cursor-pointer whitespace-nowrap rounded-lg px-3 py-2 text-sm font-semibold text-blue-800 transition-colors duration-150 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
                      :disabled="requestStore.haySolicitudEnCurso"
                      :aria-label="`${comidas.every((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar todas las comidas de' : 'Seleccionar todas las comidas para'} ${nombreCompleto(persona)}`"
                      @click="requestStore.alternarTodasLasComidasDePersona(persona.id)"
                    >
                      {{ comidas.every((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar todas' : 'Todas las comidas' }}
                    </button>
                    <button
                      v-if="residentesAgregadosIds.has(persona.id)"
                      type="button"
                      class="min-h-11 cursor-pointer whitespace-nowrap rounded-lg px-3 py-2 text-sm font-semibold text-red-900 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
                      :disabled="requestStore.haySolicitudEnCurso"
                      :aria-label="`Quitar a ${nombreCompleto(persona)} del borrador y eliminar sus comidas seleccionadas`"
                      @click="requestStore.quitarResidente(persona.id)"
                    >
                      Quitar Residente
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="grid gap-3 min-[768px]:grid-cols-2 lg:hidden">
          <article
            v-for="persona in requestStore.personasDelBorrador"
            :key="persona.id"
            class="grid gap-3 rounded-xl border border-slate-200 p-4 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 motion-reduce:transition-none"
            :class="comidas.some((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'bg-blue-50/50' : 'bg-white'"
          >
            <div>
              <h3 class="font-semibold text-slate-950">{{ nombreCompleto(persona) }}</h3>
              <div class="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-700">
                <p>DNI: {{ persona.dni }}</p>
                <p>Tipo de personal: {{ persona.tipo_personal?.nombre }}</p>
              </div>
              <p class="mt-2 text-sm text-slate-700">
                Tipo de menú:
                <span class="inline-flex rounded-full bg-slate-200 px-2.5 py-1 font-medium text-slate-800">
                  {{ persona.tipo_menu?.nombre ?? 'Sin tipo de menú' }}
                </span>
              </p>
            </div>

            <fieldset class="grid grid-cols-2 gap-2">
              <legend class="sr-only">Comidas para {{ nombreCompleto(persona) }}</legend>
              <label
                v-for="comida in comidas"
                :key="comida"
                class="flex min-h-11 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-800 focus-within:outline-2 focus-within:outline-offset-1 focus-within:outline-blue-700"
                :class="requestStore.haySolicitudEnCurso ? 'cursor-not-allowed' : 'cursor-pointer'"
                :for="`tarjeta-comida-${persona.id}-${idComida(comida)}`"
              >
                <input
                  :id="`tarjeta-comida-${persona.id}-${idComida(comida)}`"
                  type="checkbox"
                  class="size-5 shrink-0 cursor-pointer accent-blue-800 disabled:cursor-not-allowed"
                  :checked="requestStore.tieneSeleccion(persona.id, comida)"
                  :disabled="requestStore.haySolicitudEnCurso"
                  @change="requestStore.alternarComida(persona.id, comida)"
                />
                <span>{{ comida }}</span>
              </label>
            </fieldset>

            <button
              type="button"
              class="min-h-11 w-full cursor-pointer rounded-lg px-3 py-2 text-sm font-semibold text-blue-800 transition-colors duration-150 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="requestStore.haySolicitudEnCurso"
              :aria-label="`${comidas.every((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar todas las comidas de' : 'Seleccionar todas las comidas para'} ${nombreCompleto(persona)}`"
              @click="requestStore.alternarTodasLasComidasDePersona(persona.id)"
            >
              {{ comidas.every((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar todas' : 'Todas las comidas' }}
            </button>
            <button
              v-if="residentesAgregadosIds.has(persona.id)"
              type="button"
              class="min-h-11 w-full cursor-pointer rounded-lg px-3 py-2 text-sm font-semibold text-red-900 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="requestStore.haySolicitudEnCurso"
              :aria-label="`Quitar a ${nombreCompleto(persona)} del borrador y eliminar sus comidas seleccionadas`"
              @click="requestStore.quitarResidente(persona.id)"
            >
              Quitar Residente
            </button>
          </article>
        </div>
      </template>
    </section>

    <form class="grid gap-5" novalidate @submit.prevent="confirmarPedido">
      <section class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="titulo-periodo">
        <div>
          <h2 id="titulo-periodo" class="text-xl font-bold text-slate-950">Período del pedido</h2>
          <p class="mt-1 text-sm text-slate-700">
            Horario de corte: {{ configurationStore.horarioCorte }} del día anterior. Hoy no está disponible.
          </p>
        </div>

        <div class="grid gap-4 min-[768px]:grid-cols-2">
          <div class="grid content-start gap-1.5">
            <label for="periodicidad-pedido" class="text-sm font-semibold text-slate-900">Periodicidad</label>
            <select
              id="periodicidad-pedido"
              :value="requestStore.periodicidad"
              :disabled="!requestStore.configuracionDisponible || requestStore.enviandoPedido"
              class="min-h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-base text-slate-950 focus-visible:border-blue-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 disabled:cursor-not-allowed disabled:bg-slate-100"
              @change="requestStore.cambiarPeriodicidad($event.target.value)"
            >
              <option value="diaria">Diaria</option>
              <option value="semanal">Semanal</option>
              <option value="mensual">Mensual</option>
            </select>
          </div>

          <div class="grid content-start gap-1.5">
            <label for="fecha-inicio-pedido" class="text-sm font-semibold text-slate-900">Fecha de inicio</label>
            <input
              id="fecha-inicio-pedido"
              type="date"
              required
              :value="requestStore.fechaInicio"
              :min="requestStore.primeraFechaDisponible || undefined"
              :disabled="!requestStore.configuracionDisponible || requestStore.enviandoPedido"
              :aria-invalid="Boolean(requestStore.errorFechaInicio)"
              aria-describedby="ayuda-fecha-inicio error-fecha-inicio"
              class="min-h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-base text-slate-950 focus-visible:border-blue-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 disabled:cursor-not-allowed disabled:bg-slate-100"
              @change="requestStore.cambiarFechaInicio($event.target.value)"
            />
            <p id="ayuda-fecha-inicio" class="text-sm text-slate-600">
              Elegí una fecha desde el {{ formatearFecha(requestStore.primeraFechaDisponible) || '—' }}.
            </p>
            <p
              v-if="requestStore.errorFechaInicio"
              id="error-fecha-inicio"
              class="text-sm font-medium text-red-800"
              role="alert"
            >
              {{ requestStore.errorFechaInicio }}
            </p>
            <span v-else id="error-fecha-inicio" class="sr-only">Sin errores de validación.</span>
            <p v-if="requestStore.fechaInicioDisponible && fechaLimiteTexto" class="text-sm font-medium text-slate-700">
              {{ fechaLimiteTexto }}
            </p>
          </div>
        </div>
      </section>

      <section class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="titulo-vista-previa">
        <div>
          <h2 id="titulo-vista-previa" class="text-xl font-bold text-slate-950">Vista previa por día</h2>
          <p class="mt-1 text-sm text-slate-700">
            Revisá las solicitudes que se registrarían antes de confirmar.
          </p>
        </div>

        <div v-if="requestStore.periodicidad !== 'diaria' && requestStore.fechasPeriodo.length" class="grid gap-3">
          <p class="text-sm font-medium text-slate-800">Días del período</p>
          <div class="flex flex-wrap gap-2" aria-label="Fechas que se incluirán o excluirán del pedido">
            <button
              v-for="fecha in requestStore.fechasPeriodo"
              :key="fecha"
              type="button"
              class="flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border px-3 py-2 text-sm font-semibold transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed"
              :class="requestStore.fechasExcluidas.includes(fecha)
                ? 'border-slate-400 bg-slate-100 text-slate-700 hover:bg-slate-200'
                : 'border-blue-300 bg-blue-50 text-blue-900 hover:border-blue-500 hover:bg-blue-100'"
              :aria-pressed="requestStore.fechasExcluidas.includes(fecha)"
              :aria-label="`${obtenerDiaSemanaCorto(fecha)} ${formatearFecha(fecha)}: ${requestStore.fechasExcluidas.includes(fecha) ? 'excluido' : 'incluido'}`"
              :disabled="requestStore.enviandoPedido"
              @click="requestStore.alternarExclusion(fecha)"
            >
              <span>{{ obtenerDiaSemanaCorto(fecha) }} {{ formatearFecha(fecha).slice(0, 5) }}</span>
              <span class="rounded-full bg-white/80 px-2 py-0.5 text-sm">
                {{ requestStore.fechasExcluidas.includes(fecha) ? 'Excluido' : 'Incluido' }}
              </span>
            </button>
          </div>
          <div class="flex flex-wrap gap-2">
            <button
              type="button"
              class="min-h-11 cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="requestStore.enviandoPedido"
              @click="requestStore.excluirFinesDeSemana()"
            >
              Excluir sábados y domingos
            </button>
            <button
              type="button"
              class="min-h-11 cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="requestStore.enviandoPedido || !requestStore.fechasExcluidas.length"
              @click="requestStore.incluirTodosLosDias()"
            >
              Incluir todos los días
            </button>
          </div>
        </div>

        <div v-if="requestStore.vistaPreviaPorDia.length" class="grid gap-3 min-[768px]:grid-cols-2 min-[1025px]:grid-cols-3">
          <article
            v-for="dia in requestStore.vistaPreviaPorDia"
            :key="dia.fecha"
            class="grid content-start gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <div class="flex flex-wrap items-start justify-between gap-2">
              <h3 class="font-bold text-slate-950">
                {{ obtenerDiaSemanaCorto(dia.fecha) }} {{ formatearFecha(dia.fecha) }}
              </h3>
              <span class="rounded-full bg-slate-100 px-2.5 py-1 text-sm font-semibold text-slate-700">
                {{ dia.cantidad }} solicitudes
              </span>
            </div>

            <ul class="grid grid-cols-2 gap-2 text-sm text-slate-800">
              <li v-for="fila in dia.porComida" :key="fila.comida" class="rounded-lg bg-slate-50 px-3 py-2">
                <span class="font-medium">{{ fila.comida }}:</span> {{ fila.cantidad }}
              </li>
            </ul>

            <details class="group rounded-lg border border-slate-200">
              <summary class="min-h-11 cursor-pointer rounded-lg px-3 py-2.5 text-sm font-semibold text-blue-800 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700">
                Ver detalle de personas y comidas
              </summary>
              <ul class="grid gap-2 border-t border-slate-200 p-3 text-sm text-slate-800">
                <li
                  v-for="(solicitud, indice) in dia.solicitudes"
                  :key="`${dia.fecha}-${solicitud.persona.id}-${solicitud.comida}-${indice}`"
                  class="rounded-lg bg-slate-50 px-3 py-2"
                >
                  {{ nombreCompleto(solicitud.persona) }} · {{ solicitud.comida }}
                </li>
              </ul>
            </details>
          </article>
        </div>
        <p v-else class="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700" role="status">
          {{ requestStore.fechasPeriodo.length ? 'No hay días incluidos para mostrar.' : 'Elegí una fecha disponible para ver la vista previa.' }}
        </p>
      </section>

      <section class="grid gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-label="Confirmación del pedido">
        <ApiErrorNotice
          v-if="requestStore.errorEnvio"
          :error="requestStore.errorEnvio"
          :accion-reintentar="requestStore.confirmarPedido"
        />
        <ul v-if="fechasErrorCorte.length" class="grid gap-2 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-800" aria-label="Fechas rechazadas por el horario de corte">
          <li v-for="fila in fechasErrorCorte" :key="`${fila.fecha}-${fila.motivo}`">
            {{ formatearFecha(fila.fecha) }}: {{ fila.motivo }}
          </li>
        </ul>
        <p v-if="mensajeResultado" class="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm font-medium text-blue-900" role="status" aria-live="polite">
          {{ mensajeResultado }}
        </p>
        <button
          type="submit"
          class="min-h-12 w-full cursor-pointer rounded-xl bg-blue-800 px-5 py-3 text-base font-semibold text-white transition-colors duration-150 hover:bg-blue-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:bg-slate-400 min-[768px]:w-fit"
          :disabled="!requestStore.puedeConfirmar"
          :aria-busy="requestStore.enviandoPedido"
        >
          {{ requestStore.enviandoPedido ? 'Enviando pedido…' : 'Confirmar pedido' }}
        </button>
        <p v-if="requestStore.motivoBloqueoConfirmacion" class="text-sm text-slate-700" role="status">
          {{ requestStore.motivoBloqueoConfirmacion }}
        </p>
      </section>
    </form>
  </section>
</template>
