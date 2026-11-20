<script setup>
/** Resume por día las solicitudes que se crearían con la carga actual. */
import { useRequestStore } from '@/stores/request'
import { formatearFecha, obtenerDiaSemanaCorto } from '@/request/dates'

const requestStore = useRequestStore()

/** Devuelve el nombre completo usado en las solicitudes del pedido. */
function nombreCompleto(persona) {
  return String(persona.apellido ?? '') + ', ' + String(persona.nombre ?? '')
}

/** Capitaliza el menú únicamente para presentación. */
function nombreMenu(tipoMenu) {
  const nombre = tipoMenu?.nombre
  if (!nombre) return 'Sin tipo de menú'
  return nombre.charAt(0).toLocaleUpperCase('es-AR') + nombre.slice(1)
}

/** Presenta la condición almacenada con la tilde usada en la interfaz. */
function presentarCondicion(condicion) {
  return condicion === 'Excepcion' ? 'Excepción' : condicion
}

/** Devuelve las clases del distintivo según la condición calculada. */
function clasesCondicion(condicion) {
  return presentarCondicion(condicion) === 'Regular'
    ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
    : 'border-amber-200 bg-amber-50 text-amber-900'
}
</script>

<template>
      <section
        v-if="!modoEdicion"
        class="order-3 grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6 lg:col-start-1 lg:row-start-2"
        aria-labelledby="titulo-vista-previa"
      >
        <div>
          <h2 id="titulo-vista-previa" class="text-xl font-bold text-slate-950">
            Vista previa por día
          </h2>
          <p class="mt-1 text-sm text-slate-700">
            Revisá las solicitudes que se registrarían antes de confirmar.
          </p>
        </div>

        <p
          v-if="!requestStore.solicitudesOrdenadas.length"
          class="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700"
          role="status"
        >
          Seleccioná al menos una comida para ver la vista previa.
        </p>
        <template v-else>
          <p v-if="requestStore.vistaPreviaPorDia.length" class="text-sm text-slate-700">
            Se aplica la misma selección a cada día del período.
          </p>
          <div
            v-if="requestStore.vistaPreviaPorDia.length"
            class="max-h-96 overflow-y-auto rounded-xl border border-slate-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
            tabindex="0"
            role="region"
            aria-label="Vista previa de los pedidos por día"
          >
            <details
              v-for="dia in requestStore.vistaPreviaPorDia"
              :key="dia.fecha"
              class="border-b border-slate-200 last:border-b-0"
            >
              <summary
                class="grid min-h-12 cursor-pointer grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 px-3 py-2 text-sm text-slate-800 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-inset focus-visible:outline-blue-700 sm:grid-cols-[minmax(8rem,0.8fr)_auto_minmax(0,2fr)] sm:px-4"
              >
                <span class="font-semibold text-slate-950"
                  >{{ obtenerDiaSemanaCorto(dia.fecha) }} {{ formatearFecha(dia.fecha) }}</span
                >
                <span
                  class="rounded-full bg-slate-100 px-2.5 py-1 text-sm font-semibold text-slate-700"
                  >{{ dia.cantidad }} solicitudes</span
                >
                <span class="col-span-2 text-sm text-slate-700 sm:col-span-1 sm:text-right">
                  <template v-for="(fila, indice) in dia.porComida" :key="fila.comida">
                    <span v-if="indice" aria-hidden="true"> · </span>{{ fila.comida }}
                    {{ fila.cantidad }}
                  </template>
                </span>
              </summary>
              <ul
                class="grid gap-2 border-t border-slate-200 bg-slate-50 p-3 text-sm text-slate-800 sm:grid-cols-2"
              >
                <li
                  v-for="(solicitud, indice) in dia.solicitudes"
                  :key="`${dia.fecha}-${solicitud.persona.id}-${solicitud.comida}-${indice}`"
                  class="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-white px-3 py-2"
                >
                  <span class="text-slate-800">
                    {{ nombreCompleto(solicitud.persona) }} · {{ solicitud.comida }} ·
                    {{ nombreMenu(solicitud.persona.tipo_menu) }}
                  </span>
                  <span
                    v-if="
                      requestStore.estimacionesPorClave[
                        `${solicitud.persona.id}:${solicitud.comida}`
                      ]
                    "
                    class="inline-flex items-center gap-1 rounded-full border px-2 py-1 text-sm font-semibold"
                    :class="
                      clasesCondicion(
                        requestStore.estimacionesPorClave[
                          `${solicitud.persona.id}:${solicitud.comida}`
                        ].condicion,
                      )
                    "
                  >
                    <span aria-hidden="true">{{
                      requestStore.estimacionesPorClave[
                        `${solicitud.persona.id}:${solicitud.comida}`
                      ].condicion === 'Regular'
                        ? '✓'
                        : '!'
                    }}</span>
                    {{
                      requestStore.estimacionesPorClave[
                        `${solicitud.persona.id}:${solicitud.comida}`
                      ].condicion
                    }}
                  </span>
                </li>
              </ul>
            </details>
          </div>
          <p
            v-else
            class="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700"
            role="status"
          >
            No hay días incluidos para mostrar.
          </p>
        </template>
      </section>
</template>
