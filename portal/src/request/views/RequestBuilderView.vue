<script setup>
/** Presenta el borrador de comidas del sector y permite incorporar Residentes. */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import { COMIDAS_PEDIDO } from '@/request/constants'
import { useAuthStore } from '@/stores/auth'
import { useRequestStore } from '@/stores/request'

const requestStore = useRequestStore()
const authStore = useAuthStore()
const comidas = COMIDAS_PEDIDO
const textoBusqueda = ref('')
const debounceMs = 350
let temporizadorBusqueda = null

const residentesAgregadosIds = computed(
  () => new Set(requestStore.residentesAgregados.map((persona) => persona.id)),
)
const sectorNombre = computed(() => authStore.usuario?.sector?.nombre ?? '')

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

watch(textoBusqueda, (valor) => {
  if (temporizadorBusqueda) clearTimeout(temporizadorBusqueda)
  requestStore.limpiarBusquedaResidentes()
  if (!valor.trim()) return
  temporizadorBusqueda = setTimeout(() => {
    void requestStore.buscarResidentes(valor, 1)
  }, debounceMs)
})

onMounted(() => {
  void requestStore.cargarDatosIniciales()
})

onUnmounted(() => {
  if (temporizadorBusqueda) clearTimeout(temporizadorBusqueda)
  requestStore.limpiarBusquedaResidentes()
})
</script>

<template>
  <section class="mx-auto grid w-full max-w-[90rem] gap-6" aria-labelledby="titulo-carga-pedidos">
    <header class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
      <p class="mb-1 text-sm font-semibold uppercase tracking-wide text-blue-800">Jefe de Servicio</p>
      <h1 id="titulo-carga-pedidos" class="text-2xl font-bold text-slate-950 sm:text-3xl">
        Carga de pedidos
      </h1>
      <p class="mt-2 text-slate-700">
        Seleccioná las comidas de cada persona del sector. El sector se toma de tu sesión.
      </p>
      <p v-if="requestStore.sectorId" class="mt-2 text-sm font-medium text-slate-800">
        Sector asignado: {{ sectorNombre }}
      </p>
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
          class="min-h-12 w-full rounded-lg border border-slate-400 bg-white px-3.5 py-2.5 text-base text-slate-950 placeholder:text-slate-500 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:bg-slate-100"
        />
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
          class="flex flex-col justify-between gap-3 rounded-xl border border-slate-300 bg-slate-50 p-4 sm:flex-row sm:items-center"
        >
          <div class="min-w-0">
            <h3 class="font-semibold text-slate-950">{{ nombreCompleto(persona) }}</h3>
            <p class="mt-0.5 text-sm text-slate-700">DNI: {{ persona.dni }}</p>
            <p class="text-sm text-slate-700">Menú: {{ persona.tipo_menu?.nombre ?? 'Sin tipo de menú' }}</p>
          </div>
          <button
            type="button"
            class="min-h-11 shrink-0 rounded-lg border px-4 py-2.5 text-sm font-semibold focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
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
            class="min-h-11 rounded-lg border border-slate-400 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:opacity-50"
            :disabled="requestStore.haySolicitudEnCurso || requestStore.paginaResidentes <= 1"
            @click="cambiarPaginaResidentes(requestStore.paginaResidentes - 1)"
          >
            Anterior
          </button>
          <button
            type="button"
            class="min-h-11 rounded-lg border border-slate-400 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:opacity-50"
            :disabled="requestStore.haySolicitudEnCurso || requestStore.paginaResidentes >= requestStore.paginasResidentes"
            @click="cambiarPaginaResidentes(requestStore.paginaResidentes + 1)"
          >
            Siguiente
          </button>
        </div>
      </div>
    </section>

    <section class="grid gap-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="titulo-borrador">
      <div class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 id="titulo-borrador" class="text-xl font-bold text-slate-950">Personas del pedido en construcción</h2>
          <p class="mt-1 text-sm text-slate-700">
            {{ requestStore.solicitudesOrdenadas.length }} comidas seleccionadas
          </p>
        </div>
        <button
          type="button"
          class="min-h-11 rounded-lg border border-red-800 bg-white px-4 py-2.5 text-sm font-semibold text-red-900 hover:bg-red-50 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-red-700 disabled:cursor-not-allowed disabled:opacity-50"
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
        <div class="grid gap-3 min-[768px]:grid-cols-2 min-[1025px]:grid-cols-4" aria-label="Acciones masivas por comida">
          <button
            v-for="comida in comidas"
            :key="comida"
            type="button"
            class="min-h-12 rounded-lg border border-blue-800 bg-blue-50 px-3 py-2 text-left text-sm font-semibold text-blue-950 hover:bg-blue-100 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
            :disabled="requestStore.haySolicitudEnCurso || requestStore.personasDelBorrador.length === 0"
            :aria-label="`${requestStore.personasDelBorrador.length > 0 && requestStore.personasDelBorrador.every((persona) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar' : 'Seleccionar'} ${comida} para todas las personas`"
            @click="requestStore.alternarComidaParaTodosDelBorrador(comida)"
          >
            {{ requestStore.personasDelBorrador.length > 0 && requestStore.personasDelBorrador.every((persona) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar de todos' : 'Seleccionar para todos' }} · {{ comida }}
          </button>
        </div>

        <div
          class="w-full overflow-x-auto rounded-xl border border-slate-300 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
          role="region"
          aria-label="Tabla de personas y comidas; desplazate horizontalmente para ver todas las columnas"
          tabindex="0"
        >
          <table class="w-full min-w-[900px] border-collapse text-left text-sm">
            <thead class="bg-slate-100 text-slate-900">
              <tr>
                <th scope="col" class="border-b border-slate-300 px-3 py-3 font-bold">Apellido y nombre</th>
                <th scope="col" class="border-b border-slate-300 px-3 py-3 font-bold">DNI</th>
                <th scope="col" class="border-b border-slate-300 px-3 py-3 font-bold">Tipo de personal</th>
                <th scope="col" class="border-b border-slate-300 px-3 py-3 font-bold">Tipo de menú</th>
                <th v-for="comida in comidas" :key="comida" scope="col" class="border-b border-slate-300 px-3 py-3 text-center font-bold">
                  {{ comida }}
                </th>
                <th scope="col" class="border-b border-slate-300 px-3 py-3 font-bold">Acciones</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-200">
              <tr v-for="persona in requestStore.personasDelBorrador" :key="persona.id" class="align-middle even:bg-slate-50">
                <th scope="row" class="whitespace-nowrap px-3 py-3 font-semibold text-slate-950">
                  {{ nombreCompleto(persona) }}
                </th>
                <td class="whitespace-nowrap px-3 py-3 text-slate-800">{{ persona.dni }}</td>
                <td class="whitespace-nowrap px-3 py-3 capitalize text-slate-800">{{ persona.tipo_personal?.nombre }}</td>
                <td class="whitespace-nowrap px-3 py-3 font-medium capitalize text-slate-800">{{ persona.tipo_menu?.nombre ?? 'Sin tipo de menú' }}</td>
                <td v-for="comida in comidas" :key="comida" class="px-3 py-2 text-center">
                  <label
                    class="inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center rounded-lg focus-within:outline-3 focus-within:outline-offset-1 focus-within:outline-blue-700"
                    :for="`comida-${persona.id}-${idComida(comida)}`"
                  >
                    <input
                      :id="`comida-${persona.id}-${idComida(comida)}`"
                      type="checkbox"
                      class="size-6 cursor-pointer accent-blue-800"
                      :checked="requestStore.tieneSeleccion(persona.id, comida)"
                      :disabled="requestStore.haySolicitudEnCurso"
                      :aria-label="`${nombreCompleto(persona)}: ${comida}`"
                      @change="requestStore.alternarComida(persona.id, comida)"
                    />
                    <span class="sr-only">{{ nombreCompleto(persona) }}: {{ comida }}</span>
                  </label>
                </td>
                <td class="px-3 py-2">
                  <div class="flex items-center gap-2">
                    <button
                      type="button"
                      class="min-h-11 whitespace-nowrap rounded-lg border border-blue-800 bg-white px-3 py-2 text-xs font-semibold text-blue-950 hover:bg-blue-50 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:opacity-50"
                      :disabled="requestStore.haySolicitudEnCurso"
                      :aria-label="`${comidas.every((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar todas las comidas de' : 'Seleccionar todas las comidas para'} ${nombreCompleto(persona)}`"
                      @click="requestStore.alternarTodasLasComidasDePersona(persona.id)"
                    >
                      {{ comidas.every((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar todas' : 'Todas las comidas' }}
                    </button>
                    <button
                      v-if="residentesAgregadosIds.has(persona.id)"
                      type="button"
                      class="min-h-11 whitespace-nowrap rounded-lg px-3 py-2 text-xs font-semibold text-red-900 hover:bg-red-50 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-red-700 disabled:opacity-50"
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
        <p class="text-xs leading-relaxed text-slate-600">
          En pantallas angostas, desplazate horizontalmente dentro de la tabla para acceder a las cuatro comidas y acciones.
        </p>
      </template>
    </section>
  </section>
</template>
