<script setup>
/** Presenta el cupo vigente y la estimación de solicitudes del pedido. */
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import { useRequestStore } from '@/stores/request'

defineProps({ modoEdicion: { type: Boolean, default: false } })
const requestStore = useRequestStore()

/** Capitaliza el nombre del menú solo al presentarlo. */
function nombreMenu(tipoMenu) {
  const nombre = tipoMenu?.nombre
  if (!nombre) return 'Sin tipo de menú'
  return nombre.charAt(0).toLocaleUpperCase('es-AR') + nombre.slice(1)
}
</script>

<template>
            <section
              class="grid min-w-0 content-start gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
              aria-labelledby="titulo-cupos-totales"
            >
              <div>
                <h2 id="titulo-cupos-totales" class="text-base font-bold text-slate-950">
                  {{ modoEdicion ? 'Cupo y totales del pedido' : 'Cupo y totales por día' }}
                </h2>
          <p class="mt-1 text-sm text-slate-700">
            {{ modoEdicion ? 'Estimación con el cupo vigente. La condición definitiva la calcula el sistema al guardar.' : 'Estimación con el cupo actual. La condición definitiva la calcula el sistema al registrar el pedido.' }}
            Sin cupo asignado, las solicitudes quedan como Excepción.
                </p>
              </div>
              <div v-if="requestStore.cargandoCupos" class="py-2">
                <LoadingSpinner etiqueta="Cargando cupos del sector…" />
              </div>
              <ApiErrorNotice
                v-else-if="requestStore.errorCupos"
                :error="requestStore.errorCupos"
                :accion-reintentar="requestStore.cargarCupos"
                siempre-reintentar
              />
              <template v-else-if="requestStore.estimacionCupos">
                <p
                  v-if="requestStore.comidasConExcepciones.length"
                  class="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm font-medium text-amber-900"
                  role="status"
                >
                  Hay excepciones:
                  <span
                    v-for="(comida, indice) in requestStore.comidasConExcepciones"
                    :key="comida.comida"
                  >
                    <span v-if="indice" aria-hidden="true"> · </span>{{ comida.comida }}:
                    {{ comida.excepciones }}
                  </span>
                </p>
                <div class="grid gap-2 md:grid-cols-2 lg:grid-cols-1">
                  <article
                    v-for="comida in requestStore.estimacionCupos.porComida"
                    :key="comida.comida"
                    class="grid min-w-0 gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2"
                  >
                    <div class="flex items-center justify-between gap-2">
                      <h3 class="font-semibold text-slate-950">{{ comida.comida }}</h3>
                      <span
                        class="rounded-full bg-slate-100 px-2.5 py-1 text-sm font-semibold text-slate-800"
                      >
                        {{ comida.cupo ? `Cupo ${comida.cupo}` : 'Sin cupo' }}
                      </span>
                    </div>
                    <template v-if="comida.cupo">
                      <div
                        class="h-2 overflow-hidden rounded-full bg-slate-200"
                        role="progressbar"
                        :aria-label="`Uso del cupo de ${comida.comida}`"
                        :aria-valuemin="0"
                        :aria-valuemax="comida.cupo"
                        :aria-valuenow="comida.regulares"
                      >
                        <div
                          class="h-full rounded-full bg-blue-700 transition-[width] duration-150 motion-reduce:transition-none"
                          :style="{ width: `${comida.porcentajeUso}%` }"
                        />
                      </div>
                      <p class="text-sm font-medium text-slate-700">
                        Usado {{ comida.regulares }} de {{ comida.cupo }} · Quedan
                        {{ comida.cupoRestante }}
                      </p>
                    </template>
                    <p class="flex flex-wrap items-center gap-x-1.5 text-sm text-slate-800">
                      <span>
                        {{ comida.solicitadas }}
                        {{ comida.solicitadas === 1 ? 'solicitada' : 'solicitadas' }}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span class="font-semibold text-emerald-800">
                        {{ comida.regulares }}
                        {{ comida.regulares === 1 ? 'regular' : 'regulares' }}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span class="font-semibold text-amber-900">
                        {{ comida.excepciones }}
                        {{ comida.excepciones === 1 ? 'excepción' : 'excepciones' }}
                      </span>
                    </p>
                    <p
                      v-if="comida.solicitadas"
                      class="flex flex-wrap gap-x-2 text-sm text-slate-600"
                    >
                      <template v-for="(menu, indice) in comida.porTipoMenu" :key="menu.nombre">
                        <span v-if="indice" aria-hidden="true">·</span>
                        <span>{{ nombreMenu({ nombre: menu.nombre }) }} {{ menu.cantidad }}</span>
                      </template>
                    </p>
                  </article>
                </div>
                <details class="rounded-xl border border-slate-200">
                  <summary
                    class="min-h-11 cursor-pointer px-3 py-2 text-sm font-semibold text-blue-900 hover:bg-slate-50"
                  >
                    Ver matriz completa por comida y menú
                  </summary>
                  <div class="p-3">
                    <dl class="grid gap-2 text-sm text-slate-800">
                      <div
                        v-for="fila in requestStore.estimacionCupos.matriz"
                        :key="fila.comida"
                        class="grid gap-1 border-b border-slate-200 pb-2 last:border-0"
                      >
                        <dt class="font-semibold">{{ fila.comida }}</dt>
                        <dd class="flex flex-wrap gap-x-3 gap-y-1">
                          <span v-for="menu in fila.porTipoMenu" :key="menu.nombre"
                            >{{ nombreMenu({ nombre: menu.nombre }) }}: {{ menu.cantidad }}</span
                          >
                        </dd>
                      </div>
                    </dl>
                  </div>
                </details>
              </template>
            </section>
</template>
