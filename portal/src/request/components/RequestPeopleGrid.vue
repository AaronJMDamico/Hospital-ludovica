<script setup>
/** Presenta las selecciones del borrador y su estimación de Regular o Excepción. */
import { computed } from 'vue'
import { COMIDAS_PEDIDO } from '@/request/constants'
import { useRequestStore } from '@/stores/request'

defineProps({ modoEdicion: { type: Boolean, default: false } })
const requestStore = useRequestStore()
const comidas = COMIDAS_PEDIDO
const residentesAgregadosIds = computed(() =>
  new Set(requestStore.residentesAgregados.map((persona) => persona.id)),
)

/** Devuelve el nombre completo que se muestra en la grilla. */
function nombreCompleto(persona) {
  return `${persona.apellido}, ${persona.nombre}`
}

/** Uniforma el nombre del tipo de personal solo para presentación. */
function nombreTipoPersonal(nombre) {
  return String(nombre ?? '')
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((palabra) => palabra.charAt(0).toLocaleUpperCase('es-AR') + palabra.slice(1).toLocaleLowerCase('es-AR'))
    .join(' ')
}

/** Convierte el nombre canónico de una comida en una clave HTML. */
function idComida(comida) {
  return comida.toLocaleLowerCase('es-AR')
}

/** Capitaliza el nombre del menú solo al mostrarlo. */
function nombreMenu(tipoMenu) {
  const nombre = tipoMenu?.nombre
  if (!nombre) return 'Sin tipo de menú'
  return nombre.charAt(0).toLocaleUpperCase('es-AR') + nombre.slice(1)
}

/** Devuelve las clases del distintivo de condición estimada. */
function clasesCondicion(condicion) {
  return condicion === 'Regular'
    ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
    : 'border-amber-200 bg-amber-50 text-amber-900'
}
</script>

<template>
        <div class="grid gap-4 border-t border-slate-200 pt-4">
          <div class="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div class="flex flex-wrap items-center gap-3">
              <h2 id="titulo-borrador" class="text-xl font-bold text-slate-950">
                {{ modoEdicion ? 'Personas del pedido' : 'Personas del pedido en construcción' }}
              </h2>
              <span
                class="inline-flex rounded-full bg-slate-100 px-2.5 py-1 text-sm font-semibold text-slate-700"
                >{{ requestStore.solicitudesOrdenadas.length }} comidas seleccionadas</span
              >
            </div>
            <button
              type="button"
              class="min-h-11 w-fit cursor-pointer rounded-xl border border-red-800 bg-white px-4 py-2.5 text-sm font-semibold text-red-900 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="
                requestStore.haySolicitudEnCurso || requestStore.solicitudesOrdenadas.length === 0
              "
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
            <div
              class="flex flex-wrap items-center gap-2.5 sm:gap-3"
              aria-label="Acciones masivas por comida"
            >
              <span class="basis-full text-sm font-semibold text-slate-800 sm:basis-auto"
                >Seleccionar para todos</span
              >
              <button
                v-for="comida in comidas"
                :key="comida"
                type="button"
                class="min-h-11 cursor-pointer rounded-full border px-4 py-2 text-sm font-semibold transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
                :class="
                  requestStore.personasDelBorrador.length > 0 &&
                  requestStore.personasDelBorrador.every((persona) =>
                    requestStore.tieneSeleccion(persona.id, comida),
                  )
                    ? 'border-blue-800 bg-blue-800 text-white hover:bg-blue-900'
                    : 'border-blue-300 bg-blue-50 text-blue-900 hover:border-blue-500 hover:bg-blue-100'
                "
                :disabled="
                  requestStore.haySolicitudEnCurso || requestStore.personasDelBorrador.length === 0
                "
                :aria-pressed="
                  requestStore.personasDelBorrador.length > 0 &&
                  requestStore.personasDelBorrador.every((persona) =>
                    requestStore.tieneSeleccion(persona.id, comida),
                  )
                "
                :aria-label="`${requestStore.personasDelBorrador.length > 0 && requestStore.personasDelBorrador.every((persona) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar de todos' : 'Seleccionar para todos'}: ${comida}`"
                @click="requestStore.alternarComidaParaTodosDelBorrador(comida)"
              >
                {{ comida }}
              </button>
            </div>

            <div class="@container min-w-0">
              <div class="hidden rounded-xl border border-slate-200 @4xl:block">
                <table class="w-full table-fixed border-collapse text-left text-sm">
                  <colgroup>
                    <col class="w-[29%]" />
                    <col class="w-[13%]" />
                    <col v-for="comida in comidas" :key="`col-${comida}`" class="w-[8.5%]" />
                    <col class="w-[24%]" />
                  </colgroup>
                  <thead class="bg-slate-50 text-sm uppercase tracking-wide text-slate-700">
                    <tr>
                      <th scope="col" class="border-b border-slate-200 px-3 py-3 font-bold">
                        Persona
                      </th>
                      <th scope="col" class="border-b border-slate-200 px-2 py-3 font-bold">
                        Tipo de menú
                      </th>
                      <th
                        v-for="comida in comidas"
                        :key="comida"
                        scope="col"
                        class="wrap-break-word border-b border-slate-200 px-1 py-3 text-center font-bold"
                      >
                        {{ comida }}
                      </th>
                      <th
                        scope="col"
                        class="border-b border-slate-200 px-2 py-3 text-center font-bold"
                      >
                        Todas las comidas
                      </th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-slate-200">
                    <tr
                      v-for="persona in requestStore.personasDelBorrador"
                      :key="persona.id"
                      class="align-middle transition-colors duration-150 hover:bg-blue-50/70 motion-reduce:transition-none"
                      :class="
                        comidas.some((comida) => requestStore.tieneSeleccion(persona.id, comida))
                          ? 'bg-blue-50/40'
                          : 'bg-white even:bg-slate-50'
                      "
                    >
                      <th scope="row" class="px-3 py-3 font-semibold text-slate-950">
                        <span class="block wrap-break-word">{{ nombreCompleto(persona) }}</span>
                        <span v-if="modoEdicion && !persona.activo" class="mt-1 inline-flex rounded-full bg-slate-100 px-2.5 py-1 text-sm font-medium text-slate-700">Persona inactiva</span>
                        <span class="mt-1 block wrap-break-word text-sm font-normal text-slate-600"
                          >DNI {{ persona.dni }} ·
                          {{ nombreTipoPersonal(persona.tipo_personal?.nombre) }}</span
                        >
                      </th>
                      <td class="px-2 py-3">
                        <span
                          class="inline-flex rounded-full bg-slate-100 px-2.5 py-1 font-medium text-slate-800"
                          >{{ nombreMenu(persona.tipo_menu) }}</span
                        >
                      </td>
                      <td v-for="comida in comidas" :key="comida" class="px-1 py-3 text-center">
                        <label
                          class="mx-auto flex min-h-11 w-full max-w-full min-w-0 flex-col items-center justify-center gap-0.5 rounded-lg focus-within:outline-2 focus-within:outline-offset-1 focus-within:outline-blue-700"
                          :class="
                            requestStore.haySolicitudEnCurso
                              ? 'cursor-not-allowed'
                              : 'cursor-pointer'
                          "
                          :for="`tabla-comida-${persona.id}-${idComida(comida)}`"
                        >
                          <input
                            :id="`tabla-comida-${persona.id}-${idComida(comida)}`"
                            type="checkbox"
                            class="size-5 cursor-pointer accent-blue-800 disabled:cursor-not-allowed"
                            :checked="requestStore.tieneSeleccion(persona.id, comida)"
                            :disabled="requestStore.haySolicitudEnCurso"
                            :aria-label="`${nombreCompleto(persona)}: ${comida}${requestStore.estimacionesPorClave[`${persona.id}:${comida}`] ? `, ${requestStore.estimacionesPorClave[`${persona.id}:${comida}`].condicion}` : ''}`"
                            @change="requestStore.alternarComida(persona.id, comida)"
                          />
                          <span
                            v-if="requestStore.estimacionesPorClave[`${persona.id}:${comida}`]"
                            class="inline-flex max-w-full flex-wrap items-center justify-center gap-x-1 break-all text-center text-sm font-semibold leading-tight"
                            :class="
                              clasesCondicion(
                                requestStore.estimacionesPorClave[`${persona.id}:${comida}`]
                                  .condicion,
                              )
                            "
                            aria-hidden="true"
                          >
                            <span aria-hidden="true">{{
                              requestStore.estimacionesPorClave[`${persona.id}:${comida}`]
                                .condicion === 'Regular'
                                ? '✓'
                                : '!'
                            }}</span>
                            {{
                              requestStore.estimacionesPorClave[`${persona.id}:${comida}`].condicion
                            }}
                          </span>
                          <span class="sr-only">{{ nombreCompleto(persona) }}: {{ comida }}</span>
                        </label>
                      </td>
                      <td class="px-2 py-3 text-center">
                        <button
                          type="button"
                          class="min-h-11 min-w-16 cursor-pointer rounded-lg px-3 py-2 text-sm font-semibold text-blue-800 transition-colors duration-150 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
                          :disabled="requestStore.haySolicitudEnCurso"
                          :aria-label="`${comidas.every((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar todas las comidas de' : 'Seleccionar todas las comidas de'} ${nombreCompleto(persona)}`"
                          @click="requestStore.alternarTodasLasComidasDePersona(persona.id)"
                        >
                          {{
                            comidas.every((comida) =>
                              requestStore.tieneSeleccion(persona.id, comida),
                            )
                              ? 'Quitar'
                              : 'Marcar'
                          }}
                        </button>
                        <button
                          v-if="residentesAgregadosIds.has(persona.id)"
                          type="button"
                          class="mt-1 min-h-11 cursor-pointer rounded-lg px-2 py-1 text-sm font-semibold text-red-900 transition-colors duration-150 hover:bg-red-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
                          :disabled="requestStore.haySolicitudEnCurso"
                          :aria-label="`Quitar a ${nombreCompleto(persona)} del borrador y eliminar sus comidas seleccionadas`"
                          @click="requestStore.quitarResidente(persona.id)"
                        >
                          Quitar Residente
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div class="grid gap-3 md:grid-cols-2 @4xl:hidden">
                <article
                  v-for="persona in requestStore.personasDelBorrador"
                  :key="persona.id"
                  class="grid gap-3 rounded-xl border border-slate-200 p-4 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 motion-reduce:transition-none"
                  :class="
                    comidas.some((comida) => requestStore.tieneSeleccion(persona.id, comida))
                      ? 'bg-blue-50/50'
                      : 'bg-white'
                  "
                >
                  <div>
                    <h3 class="font-semibold text-slate-950">{{ nombreCompleto(persona) }}</h3>
                    <span v-if="modoEdicion && !persona.activo" class="mt-1 inline-flex rounded-full bg-slate-100 px-2.5 py-1 text-sm font-medium text-slate-700">Persona inactiva</span>
                    <div class="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-700">
                      <p>DNI: {{ persona.dni }}</p>
                      <p>
                        Tipo de personal: {{ nombreTipoPersonal(persona.tipo_personal?.nombre) }}
                      </p>
                    </div>
                    <p class="mt-2 text-sm text-slate-700">
                      Tipo de menú:
                      <span
                        class="inline-flex rounded-full bg-slate-200 px-2.5 py-1 font-medium text-slate-800"
                        >{{ nombreMenu(persona.tipo_menu) }}</span
                      >
                    </p>
                  </div>
                  <fieldset class="grid grid-cols-2 gap-2">
                    <legend class="sr-only">Comidas para {{ nombreCompleto(persona) }}</legend>
                    <label
                      v-for="comida in comidas"
                      :key="comida"
                      class="grid min-h-11 min-w-0 grid-cols-1 gap-y-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-800 focus-within:outline-2 focus-within:outline-offset-1 focus-within:outline-blue-700"
                      :class="
                        requestStore.haySolicitudEnCurso ? 'cursor-not-allowed' : 'cursor-pointer'
                      "
                      :for="`tarjeta-comida-${persona.id}-${idComida(comida)}`"
                    >
                      <span class="flex min-w-0 flex-wrap items-center gap-2">
                        <input
                          :id="`tarjeta-comida-${persona.id}-${idComida(comida)}`"
                          type="checkbox"
                          class="size-5 shrink-0 cursor-pointer accent-blue-800 disabled:cursor-not-allowed"
                          :checked="requestStore.tieneSeleccion(persona.id, comida)"
                          :disabled="requestStore.haySolicitudEnCurso"
                          @change="requestStore.alternarComida(persona.id, comida)"
                        />
                        <span class="min-w-0 wrap-break-word">{{ comida }}</span>
                      </span>
                      <span
                        v-if="requestStore.estimacionesPorClave[`${persona.id}:${comida}`]"
                        class="ml-7 inline-flex w-fit max-w-[calc(100%-1.75rem)] flex-wrap items-center gap-1 rounded-full border px-2 py-1 text-sm font-semibold"
                        :class="
                          clasesCondicion(
                            requestStore.estimacionesPorClave[`${persona.id}:${comida}`].condicion,
                          )
                        "
                      >
                        <span aria-hidden="true">{{
                          requestStore.estimacionesPorClave[`${persona.id}:${comida}`].condicion ===
                          'Regular'
                            ? '✓'
                            : '!'
                        }}</span>
                        {{ requestStore.estimacionesPorClave[`${persona.id}:${comida}`].condicion }}
                      </span>
                    </label>
                  </fieldset>
                  <button
                    type="button"
                    class="min-h-11 w-full cursor-pointer rounded-lg px-3 py-2 text-sm font-semibold text-blue-800 transition-colors duration-150 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-50"
                    :disabled="requestStore.haySolicitudEnCurso"
                    :aria-label="`${comidas.every((comida) => requestStore.tieneSeleccion(persona.id, comida)) ? 'Quitar todas las comidas de' : 'Seleccionar todas las comidas para'} ${nombreCompleto(persona)}`"
                    @click="requestStore.alternarTodasLasComidasDePersona(persona.id)"
                  >
                    {{
                      comidas.every((comida) => requestStore.tieneSeleccion(persona.id, comida))
                        ? 'Quitar todas'
                        : 'Todas las comidas'
                    }}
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
            </div>
          </template>
        </div>
</template>
