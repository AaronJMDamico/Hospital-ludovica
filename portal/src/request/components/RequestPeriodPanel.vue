<script setup>
/** Presenta el período de carga y el calendario de exclusiones. */
import { computed } from 'vue'
import { useConfigurationStore } from '@/stores/configuration'
import { useRequestStore } from '@/stores/request'
import { crearFechaLocal, formatearFecha, formatearFechaHora } from '@/request/dates'

defineProps({ detallesErrorApi: { type: Object, required: true } })
const requestStore = useRequestStore()
const configurationStore = useConfigurationStore()
const diasSemana = ['L', 'M', 'X', 'J', 'V', 'S', 'D']
const fechaLimiteTexto = computed(() => {
  const limite = requestStore.limiteFechaInicio
  if (!limite) return ''
  const [fecha, hora] = formatearFechaHora(limite.toISOString()).split(' ')
  return 'Podés cargar este pedido hasta el ' + fecha + ' a las ' + hora + '.'
})
const bloquesCalendario = computed(() => {
  const fechas = requestStore.fechasPeriodo
  const clavesMes = [...new Set(fechas.map((fecha) => fecha.slice(0, 7)))]
  const muestraAnio = clavesMes.length > 1
  const formatoDia = new Intl.DateTimeFormat('es-AR', { weekday: 'long' })
  const formatoMes = new Intl.DateTimeFormat(
    'es-AR',
    muestraAnio ? { month: 'long', year: 'numeric' } : { month: 'long' },
  )

  return clavesMes.map((clave) => {
    const dias = fechas
      .filter((fecha) => fecha.startsWith(clave + '-'))
      .map((fecha) => {
        const fechaLocal = crearFechaLocal(fecha)
        return {
          fecha,
          numero: fechaLocal?.getDate() ?? '',
          diaSemana: fechaLocal ? formatoDia.format(fechaLocal) : '',
          fechaFormateada: formatearFecha(fecha),
        }
      })
    const primeraFecha = crearFechaLocal(dias[0]?.fecha)
    const desplazamiento = primeraFecha ? (primeraFecha.getDay() + 6) % 7 : 0
    const fechaMes = crearFechaLocal(clave + '-01')

    return {
      clave,
      encabezado: formatoMes.format(fechaMes),
      celdasVacias: Array.from({ length: desplazamiento }, (_, indice) => indice),
      dias,
    }
  })
})

/** Capitaliza la primera letra del encabezado de mes. */
function capitalizarInicio(texto) {
  return texto ? texto.charAt(0).toLocaleUpperCase('es-AR') + texto.slice(1) : ''
}
</script>

<template>
  <div class="grid gap-4">
              <section class="grid gap-4 xl:order-1" aria-labelledby="titulo-periodo">
                <div>
                  <h2 id="titulo-periodo" class="text-xl font-bold text-slate-950">
                    Período del pedido
                  </h2>
                  <p class="mt-1 text-sm text-slate-700">
                    Horario de corte: {{ configurationStore.horarioCorte }} del día anterior. Hoy no
                    está disponible.
                  </p>
                </div>

                <div class="grid gap-4 md:grid-cols-2 xl:grid-cols-1">
                  <div class="grid content-start gap-1.5">
                    <label for="periodicidad-pedido" class="text-sm font-semibold text-slate-900"
                      >Periodicidad</label
                    >
                    <select
                      id="periodicidad-pedido"
                      :value="requestStore.periodicidad"
                      :disabled="
                        !requestStore.configuracionDisponible || requestStore.enviandoPedido
                      "
                      :aria-invalid="detallesErrorApi.campos.periodicidad.length > 0"
                      aria-describedby="error-api-periodicidad"
                      class="min-h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-base text-slate-950 focus-visible:border-blue-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 disabled:cursor-not-allowed disabled:bg-slate-100"
                      @change="requestStore.cambiarPeriodicidad($event.target.value)"
                    >
                      <option value="diaria">Diaria</option>
                      <option value="semanal">Semanal</option>
                      <option value="mensual">Mensual</option>
                    </select>
                    <ul
                      v-if="detallesErrorApi.campos.periodicidad.length"
                      id="error-api-periodicidad"
                      class="grid gap-1 text-sm font-medium text-red-800"
                      role="alert"
                    >
                      <li
                        v-for="(mensaje, indice) in detallesErrorApi.campos.periodicidad"
                        :key="`periodicidad-${indice}`"
                      >
                        {{ mensaje }}
                      </li>
                    </ul>
                    <span v-else id="error-api-periodicidad" class="sr-only"
                      >Sin errores de periodicidad informados por la API.</span
                    >
                  </div>

                  <div class="grid content-start gap-1.5">
                    <label for="fecha-inicio-pedido" class="text-sm font-semibold text-slate-900"
                      >Fecha de inicio</label
                    >
                    <input
                      id="fecha-inicio-pedido"
                      type="date"
                      required
                      :value="requestStore.fechaInicio"
                      :min="requestStore.primeraFechaDisponible || undefined"
                      :disabled="
                        !requestStore.configuracionDisponible || requestStore.enviandoPedido
                      "
                      :aria-invalid="
                        Boolean(
                          requestStore.errorFechaInicio ||
                          detallesErrorApi.campos.fecha_inicio.length,
                        )
                      "
                      aria-describedby="ayuda-fecha-inicio error-fecha-inicio errores-api-fecha-inicio errores-api-fechas"
                      class="min-h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-base text-slate-950 focus-visible:border-blue-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 disabled:cursor-not-allowed disabled:bg-slate-100"
                      @change="requestStore.cambiarFechaInicio($event.target.value)"
                    />
                    <p id="ayuda-fecha-inicio" class="text-sm text-slate-600">
                      Elegí una fecha desde el
                      {{ formatearFecha(requestStore.primeraFechaDisponible) || '—' }}.
                    </p>
                    <p
                      v-if="requestStore.errorFechaInicio"
                      id="error-fecha-inicio"
                      class="text-sm font-medium text-red-800"
                      role="alert"
                    >
                      {{ requestStore.errorFechaInicio }}
                    </p>
                    <span v-else id="error-fecha-inicio" class="sr-only"
                      >Sin errores de validación.</span
                    >
                    <p
                      v-if="requestStore.fechaInicioDisponible && fechaLimiteTexto"
                      class="text-sm font-medium text-slate-700"
                    >
                      {{ fechaLimiteTexto }}
                    </p>
                    <ul
                      v-if="detallesErrorApi.fechas.length"
                      id="errores-api-fechas"
                      class="grid gap-1 text-sm font-medium text-red-800"
                      role="alert"
                      aria-label="Fechas informadas por la API"
                    >
                      <li
                        v-for="(mensaje, indice) in detallesErrorApi.fechas"
                        :key="`fecha-api-${indice}`"
                      >
                        {{ mensaje }}
                      </li>
                    </ul>
                    <span v-else id="errores-api-fechas" class="sr-only"
                      >Sin errores de fechas informados por la API.</span
                    >
                    <ul
                      v-if="detallesErrorApi.campos.fecha_inicio.length"
                      id="errores-api-fecha-inicio"
                      class="grid gap-1 text-sm font-medium text-red-800"
                      role="alert"
                    >
                      <li
                        v-for="(mensaje, indice) in detallesErrorApi.campos.fecha_inicio"
                        :key="`fecha-inicio-${indice}`"
                      >
                        {{ mensaje }}
                      </li>
                    </ul>
                    <span v-else id="errores-api-fecha-inicio" class="sr-only"
                      >Sin errores de fecha informados por la API.</span
                    >
                  </div>
                </div>
              </section>

              <section
                v-if="requestStore.periodicidad !== 'diaria' && requestStore.fechasPeriodo.length"
                class="grid min-w-0 content-start gap-4 border-t border-slate-200 pt-4"
                aria-labelledby="titulo-dias-periodo"
              >
                <h2 id="titulo-dias-periodo" class="text-base font-bold text-slate-950">
                  Días del período
                </h2>
                <div class="flex flex-wrap gap-2">
                  <button
                    type="button"
                    class="min-h-11 cursor-pointer rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
                    :disabled="requestStore.enviandoPedido"
                    @click="requestStore.excluirFinesDeSemana()"
                  >
                    Excluir sábados y domingos
                  </button>
                  <button
                    type="button"
                    class="min-h-11 cursor-pointer rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
                    :disabled="requestStore.enviandoPedido || !requestStore.fechasExcluidas.length"
                    @click="requestStore.incluirTodosLosDias()"
                  >
                    Incluir todos los días
                  </button>
                </div>
                <ul
                  v-if="detallesErrorApi.campos.fechas_excluidas.length"
                  class="grid gap-1 text-sm font-medium text-red-800"
                  role="alert"
                  aria-label="Errores de días excluidos"
                >
                  <li
                    v-for="(mensaje, indice) in detallesErrorApi.campos.fechas_excluidas"
                    :key="`exclusion-${indice}`"
                  >
                    {{ mensaje }}
                  </li>
                </ul>

                <div v-for="mes in bloquesCalendario" :key="mes.clave" class="grid gap-2">
                  <h3 class="text-sm font-semibold text-slate-900">
                    {{ capitalizarInicio(mes.encabezado) }}
                  </h3>
                  <div
                    class="grid grid-cols-7 gap-1 text-center"
                    :aria-label="`Calendario de ${mes.encabezado}`"
                  >
                    <span
                      v-for="(dia, indice) in diasSemana"
                      :key="dia"
                      class="py-1 text-sm font-semibold text-slate-600"
                      :aria-label="
                        ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'][
                          indice
                        ]
                      "
                    >
                      {{ dia }}
                    </span>
                    <span
                      v-for="hueco in mes.celdasVacias"
                      :key="`vacio-${mes.clave}-${hueco}`"
                      aria-hidden="true"
                    />
                    <button
                      v-for="dia in mes.dias"
                      :key="dia.fecha"
                      type="button"
                      class="relative flex aspect-square min-h-11 min-w-0 cursor-pointer items-center justify-center rounded-xl border text-sm font-semibold transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed"
                      :class="
                        requestStore.fechasExcluidas.includes(dia.fecha)
                          ? 'border-slate-300 bg-slate-100 text-slate-600 hover:bg-slate-200'
                          : 'border-blue-200 bg-blue-50 text-blue-900 hover:border-blue-400 hover:bg-blue-100'
                      "
                      :aria-pressed="!requestStore.fechasExcluidas.includes(dia.fecha)"
                      :aria-label="`${dia.diaSemana} ${dia.fechaFormateada}, ${requestStore.fechasExcluidas.includes(dia.fecha) ? 'excluido' : 'incluido'}`"
                      :disabled="requestStore.enviandoPedido"
                      @click="requestStore.alternarExclusion(dia.fecha)"
                    >
                      <span
                        :class="
                          requestStore.fechasExcluidas.includes(dia.fecha) ? 'line-through' : ''
                        "
                        >{{ dia.numero }}</span
                      >
                      <svg
                        v-if="requestStore.fechasExcluidas.includes(dia.fecha)"
                        class="absolute right-1 top-1 size-3.5"
                        xmlns="http://www.w3.org/2000/svg"
                        viewBox="0 0 20 20"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2"
                        aria-hidden="true"
                      >
                        <path stroke-linecap="round" d="m5 5 10 10M15 5 5 15" />
                      </svg>
                      <svg
                        v-else
                        class="absolute right-1 top-1 size-3.5"
                        xmlns="http://www.w3.org/2000/svg"
                        viewBox="0 0 20 20"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2"
                        aria-hidden="true"
                      >
                        <path stroke-linecap="round" stroke-linejoin="round" d="m4 10 4 4 8-8" />
                      </svg>
                    </button>
                  </div>
                </div>
              </section>
  </div>
</template>
