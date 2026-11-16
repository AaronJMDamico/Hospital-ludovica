<script setup>
/**
 * Tarjetas de resultados de comensales para la pantalla de búsqueda del Modo Kiosco.
 *
 * Muestra de forma destacada y legible a un brazo de distancia el nombre y apellido,
 * DNI, sector, tipo de menú y el estado de las 4 comidas del día (distinguiendo
 * con color, ícono y texto simultáneamente entre ``Autorizada pendiente``, ``Entregada``
 * y ``No autorizada``), permitiendo incorporar o quitar personas para la operación de retiro.
 */
import { TIPOS_COMIDA_KIOSCO } from '@/services/delivery'

const props = defineProps({
  /** Lista de fichas de personas agrupadas por ``agruparComidasPorPersona``. */
  personas: {
    type: Array,
    default: () => [],
  },
  /** Identificador de la comida actualmente seleccionada en el kiosco. */
  comidaSeleccionadaId: {
    type: Number,
    required: true,
  },
  /** Nombre legible de la comida seleccionada (Desayuno, Almuerzo, Merienda o Cena). */
  nombreComidaSeleccionada: {
    type: String,
    default: '',
  },
  /** Conjunto o lista de IDs de personas seleccionadas para el retiro actual. */
  personasSeleccionadasIds: {
    type: Array,
    default: () => [],
  },
})

const emit = defineEmits(['alternar-persona', 'seleccionar-todas-pendientes'])

/**
 * Obtiene la clave canónica de la comida seleccionada ('desayuno', 'almuerzo', etc.).
 *
 * @returns {string} Clave de la comida activa.
 */
function obtenerClaveComidaActiva() {
  return (
    TIPOS_COMIDA_KIOSCO.find((item) => item.id === props.comidaSeleccionadaId)?.clave ?? 'almuerzo'
  )
}

/**
 * Devuelve la información de la comida del turno activo para una ficha de persona.
 *
 * @param {object} ficha Ficha agrupada de la persona.
 * @returns {object} Estado de la comida correspondiente al turno seleccionado.
 */
function obtenerComidaTurno(ficha) {
  const clave = obtenerClaveComidaActiva()
  return (
    ficha.comidas?.[clave] ?? {
      id: props.comidaSeleccionadaId,
      clave,
      nombre: props.nombreComidaSeleccionada,
      estado: 'no_autorizada',
    }
  )
}
/**
 * Devuelve el nombre del tipo de menú vigente para el turno seleccionado,
 * o el menú general de la ficha si el turno actual no tiene autorización.
 *
 * @param {object} ficha Ficha agrupada de la persona.
 * @returns {string} Nombre del tipo de menú.
 */
function obtenerNombreMenuTurno(ficha) {
  return obtenerComidaTurno(ficha).tipoMenu?.nombre ?? ficha.tipoMenu?.nombre ?? 'General'
}

/**
 * Devuelve el nombre del sector correspondiente al turno seleccionado,
 * o el sector general de la ficha si el turno actual no tiene autorización.
 *
 * @param {object} ficha Ficha agrupada de la persona.
 * @returns {string} Nombre del sector.
 */
function obtenerNombreSectorTurno(ficha) {
  return obtenerComidaTurno(ficha).sector?.nombre ?? ficha.sector?.nombre ?? 'Sin sector'
}

/**
 * Indica si una persona ya está agregada a la bandeja de retiro actual.
 *
 * @param {number} personaId Identificador de la persona.
 * @returns {boolean}
 */
function estaSeleccionada(personaId) {
  return props.personasSeleccionadasIds.includes(personaId)
}

/**
 * Indica si la persona tiene pendiente de retiro la comida del turno actual.
 *
 * @param {object} ficha Ficha agrupada de la persona.
 * @returns {boolean}
 */
function puedeRetirarEnTurno(ficha) {
  return obtenerComidaTurno(ficha).estado === 'pendiente'
}

/**
 * Formatea la etiqueta accesible y visual de cada estado de comida.
 *
 * @param {'pendiente'|'entregada'|'no_autorizada'} estado Estado de la comida.
 * @returns {{ icono: string, texto: string, clasesPastilla: string, clasesCelda: string }}
 */
function metaEstadoComida(estado) {
  if (estado === 'pendiente') {
    return {
      icono: '✓',
      texto: 'Autorizada pendiente',
      clasesPastilla: 'border-emerald-300 bg-emerald-50 text-emerald-800',
      clasesCelda: 'border-emerald-300 bg-emerald-50/70 text-emerald-900',
    }
  }
  if (estado === 'entregada') {
    return {
      icono: '●',
      texto: 'Ya entregada',
      clasesPastilla: 'border-blue-300 bg-blue-50 text-blue-800',
      clasesCelda: 'border-blue-300 bg-blue-50/70 text-blue-900',
    }
  }
  return {
    icono: '✕',
    texto: 'No autorizada',
    clasesPastilla: 'border-slate-300 bg-slate-100 text-slate-600',
    clasesCelda: 'border-slate-200 bg-slate-50 text-slate-500',
  }
}
</script>

<template>
  <div class="flex flex-col gap-3">
    <div
      v-if="personas.length > 1"
      class="flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-slate-300 bg-slate-100 px-3.5 py-2.5"
    >
      <p class="text-sm text-slate-700">
        Mostrando <strong>{{ personas.length }}</strong> personas con comidas autorizadas hoy.
      </p>
      <button
        type="button"
        class="min-h-12 cursor-pointer rounded-lg border-2 border-emerald-700 bg-white px-3.5 py-2 text-sm font-extrabold text-emerald-700 transition-colors hover:bg-emerald-50 focus:ring-4 focus:ring-emerald-200 focus:outline-none"
        @click="emit('seleccionar-todas-pendientes')"
      >
        Seleccionar pendientes de {{ nombreComidaSeleccionada }}
      </button>
    </div>

    <ul class="flex list-none flex-col gap-3 p-0" aria-label="Comensales encontrados">
      <li
        v-for="ficha in personas"
        :key="ficha.persona.id"
        class="flex flex-col gap-3 rounded-xl border-2 bg-white p-4 shadow-2xs transition-colors"
        :class="
          estaSeleccionada(ficha.persona.id)
            ? 'border-emerald-600 bg-emerald-50/30'
            : !puedeRetirarEnTurno(ficha)
              ? 'border-slate-200 bg-slate-50/60'
              : 'border-slate-300'
        "
      >
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="flex items-center gap-3">
            <div
              class="grid size-11 shrink-0 place-items-center rounded-xl bg-blue-100 text-sm font-extrabold uppercase text-blue-800"
              aria-hidden="true"
            >
              {{ ficha.persona.nombre?.[0] ?? '' }}{{ ficha.persona.apellido?.[0] ?? '' }}
            </div>

            <div>
              <h3 class="text-lg leading-tight font-extrabold text-slate-900">
                {{ ficha.persona.nombreCompleto }}
              </h3>
              <div
                class="mt-1 flex flex-wrap items-center gap-1.5 text-sm font-semibold text-slate-700"
              >
                <span
                  class="rounded-md bg-slate-100 px-2 py-0.5 font-mono font-extrabold text-slate-900"
                >
                  DNI {{ ficha.persona.dni }}
                </span>
                <span class="text-slate-400" aria-hidden="true">•</span>
                <span>{{ obtenerNombreSectorTurno(ficha) }}</span>
              </div>
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <span
              class="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-700"
            >
              Menú: <strong>{{ obtenerNombreMenuTurno(ficha) }}</strong>
            </span>

            <span
              class="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-extrabold"
              :class="metaEstadoComida(obtenerComidaTurno(ficha).estado).clasesPastilla"
            >
              <span aria-hidden="true">
                {{ metaEstadoComida(obtenerComidaTurno(ficha).estado).icono }}
              </span>
              <span>
                {{ nombreComidaSeleccionada }}:
                {{ metaEstadoComida(obtenerComidaTurno(ficha).estado).texto }}
              </span>
            </span>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-2 sm:grid-cols-4" aria-label="Estado de comidas del día">
          <div
            v-for="tipo in TIPOS_COMIDA_KIOSCO"
            :key="tipo.id"
            class="flex flex-col gap-0.5 rounded-lg border px-2.5 py-2"
            :class="[
              metaEstadoComida(ficha.comidas[tipo.clave]?.estado).clasesCelda,
              tipo.id === comidaSeleccionadaId ? 'ring-2 ring-slate-900/20' : '',
            ]"
          >
            <span class="text-[11px] font-extrabold uppercase tracking-wider">
              {{ tipo.nombre }}
            </span>
            <span class="inline-flex items-center gap-1 text-xs font-bold">
              <span aria-hidden="true">
                {{ metaEstadoComida(ficha.comidas[tipo.clave]?.estado).icono }}
              </span>
              <span>{{ metaEstadoComida(ficha.comidas[tipo.clave]?.estado).texto }}</span>
            </span>
          </div>
        </div>

        <div>
          <button
            v-if="puedeRetirarEnTurno(ficha)"
            type="button"
            class="inline-flex min-h-12 w-full cursor-pointer items-center justify-center gap-2 rounded-xl border-2 px-4 py-2.5 text-sm font-extrabold transition-colors focus:ring-4 focus:ring-emerald-200 focus:outline-none"
            :class="
              estaSeleccionada(ficha.persona.id)
                ? 'border-emerald-700 bg-emerald-700 text-white hover:bg-emerald-800'
                : 'border-emerald-700 bg-white text-emerald-800 hover:bg-emerald-50'
            "
            @click="emit('alternar-persona', ficha)"
          >
            <span aria-hidden="true">
              {{ estaSeleccionada(ficha.persona.id) ? '✓' : '+' }}
            </span>
            <span>
              {{
                estaSeleccionada(ficha.persona.id)
                  ? `Incluido/a en el retiro de ${nombreComidaSeleccionada} (tocar para quitar)`
                  : `Seleccionar para retirar ${nombreComidaSeleccionada}`
              }}
            </span>
          </button>

          <p v-else class="rounded-lg bg-slate-100 px-3 py-2 text-xs font-semibold text-slate-700">
            <template v-if="obtenerComidaTurno(ficha).estado === 'entregada'">
              ● La vianda de <strong>{{ nombreComidaSeleccionada }}</strong> ya fue entregada hoy a
              esta persona.
            </template>
            <template v-else>
              ✕ Esta persona no tiene <strong>{{ nombreComidaSeleccionada }}</strong> autorizado
              para el día de hoy.
            </template>
          </p>
        </div>
      </li>
    </ul>
  </div>
</template>
