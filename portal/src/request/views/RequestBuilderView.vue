<script setup>
/** Presenta el borrador de comidas del sector y permite incorporar Residentes. */
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import RequestStatusBadge from '@/request/components/RequestStatusBadge.vue'
import ResidentSearchPanel from '@/request/components/ResidentSearchPanel.vue'
import RequestPeopleGrid from '@/request/components/RequestPeopleGrid.vue'
import RequestQuotaPanel from '@/request/components/RequestQuotaPanel.vue'
import RequestPreviewPanel from '@/request/components/RequestPreviewPanel.vue'
import RequestPeriodPanel from '@/request/components/RequestPeriodPanel.vue'
import { esIdPedidoValido } from '@/request/detail'
import { rutaDetallePedido, rutaEdicionPedido, rutaHistorialPedidos } from '@/request/routes'
import {
  evaluarModificacionPedido,
  formatearFecha,
  formatearFechaHora,
  obtenerDiaSemanaCorto,
} from '@/request/dates'
import { useAuthStore } from '@/stores/auth'
import { useConfigurationStore } from '@/stores/configuration'
import { useRequestDetailStore } from '@/stores/requestDetail'
import { useRequestStore } from '@/stores/request'

const route = useRoute()
const router = useRouter()
const requestStore = useRequestStore()
const detailStore = useRequestDetailStore()
const authStore = useAuthStore()
const configurationStore = useConfigurationStore()
const modoEdicion = computed(() => route.name === 'request-edit')
const idPedidoValido = computed(() => esIdPedidoValido(route.params.id))
const idEdicionInicializado = ref(null)
const ahoraEdicion = ref(new Date())
const edicionPermitidaAlEntrar = ref(false)
const cargandoEdicion = ref(false)
const errorCargaEdicion = computed(() =>
  detailStore.error || requestStore.errorPersonal || requestStore.errorCupos,
)
const pedidoNoEncontrado = computed(() =>
  modoEdicion.value && (!idPedidoValido.value || detailStore.error?.status === 404),
)
const pedidoProhibido = computed(() => modoEdicion.value && detailStore.error?.status === 403)
const pedidoElegibilidad = computed(() => evaluarModificacionPedido(
  detailStore.pedido,
  ahoraEdicion.value,
  configurationStore.configuracion ? configurationStore.horarioCorte : undefined,
))
const fechaLimiteEdicion = computed(() => pedidoElegibilidad.value.limite
  ? formatearFechaHora(pedidoElegibilidad.value.limite.toISOString())
  : '')
const mensajePedidoNoEditable = computed(() => {
  if (pedidoElegibilidad.value.motivo === 'estado') {
    return 'Solo se pueden modificar pedidos confirmados.'
  }
  if (pedidoElegibilidad.value.motivo === 'corte') {
    return `El horario de corte venció el ${fechaLimiteEdicion.value}.`
  }
  return ''
})
const bloqueoInicialEdicion = computed(() =>
  modoEdicion.value &&
  idEdicionInicializado.value === Number(route.params.id) &&
  !pedidoElegibilidad.value.permitido &&
  !edicionPermitidaAlEntrar.value,
)
let secuenciaCargaEdicion = 0
const tituloResultadoRef = ref(null)
const tituloConflictoRef = ref(null)
const buscadorResidentesRef = ref(null)
let temporizadorReloj = null

const sectorNombre = computed(() => authStore.usuario?.sector?.nombre ?? '')


/** Formatea una fecha de la API y conserva el texto si no tiene formato válido. */
function presentarFechaApi(valor) {
  return formatearFecha(valor) || String(valor ?? '')
}

/** Convierte los detalles de un 400 a mensajes y los separa por ubicación visual.
 *
 * @param {object|null} detalles Estructura ``error.detalles`` recibida de la API.
 * @returns {{campos: object, fechas: string[], avisos: string[]}} Mensajes listos para presentar.
 */
function presentarDetallesApi(detalles) {
  const campos = { periodicidad: [], fecha_inicio: [], fechas_excluidas: [] }
  const fechas = []
  const avisos = []

  /** Convierte un valor de error a texto sin descartar datos recibidos.
   *
   * @param {unknown} valor Valor enviado en los detalles de la API.
   * @returns {string} Representación legible del valor.
   */
  function texto(valor) {
    return typeof valor === 'string' ? valor : JSON.stringify(valor)
  }

  /** Aplana errores desconocidos conservando el nombre de cada clave.
   *
   * @param {string} clave Nombre del campo o ruta dentro de los detalles.
   * @param {unknown} valor Mensaje o estructura recibida de la API.
   * @returns {string[]} Mensajes con su clave para mostrarlos en el aviso.
   */
  function mensajesGenericos(clave, valor) {
    if (typeof valor === 'string') return [`${clave}: ${valor}`]
    if (Array.isArray(valor)) {
      return valor.flatMap((fila, indice) => mensajesGenericos(`${clave}[${indice}]`, fila))
    }
    if (valor && typeof valor === 'object') {
      return Object.entries(valor).flatMap(([subclave, mensaje]) =>
        mensajesGenericos(`${clave}.${subclave}`, mensaje),
      )
    }
    return [`${clave}: ${texto(valor)}`]
  }

  /** Presenta una lista de fechas y sus motivos sin cambiar el mensaje.
   *
   * @param {unknown} filas Fechas recibidas en los detalles de la API.
   * @returns {string[]} Fechas formateadas y motivos originales.
   */
  function listaFechas(filas) {
    if (!Array.isArray(filas)) return [texto(filas)]
    return filas.map((fila) => {
      if (!fila || typeof fila !== 'object') return texto(fila)
      const fecha = presentarFechaApi(fila.fecha)
      return fila.motivo ? `${fecha}: ${fila.motivo}` : `${fecha}: ${texto(fila)}`
    })
  }

  if (!detalles || typeof detalles !== 'object' || Array.isArray(detalles)) {
    return { campos, fechas, avisos }
  }

  Object.entries(detalles).forEach(([clave, valor]) => {
    if (clave === 'periodicidad' || clave === 'fecha_inicio') {
      campos[clave].push(
        ...mensajesGenericos(clave, valor).map((mensaje) => mensaje.slice(clave.length + 2)),
      )
    } else if (clave === 'fechas_excluidas') {
      campos.fechas_excluidas.push(...listaFechas(valor))
    } else if (clave === 'fechas') {
      fechas.push(...listaFechas(valor))
    } else if (clave === 'personas' && Array.isArray(valor)) {
      avisos.push(
        ...valor.map((fila) => {
          const persona = fila?.persona ?? {}
          const nombre = [persona.apellido, persona.nombre].filter(Boolean).join(', ')
          return `${nombre || `Persona ${persona.id ?? ''}`}: ${fila?.motivo ?? texto(fila)}`
        }),
      )
    } else {
      avisos.push(...mensajesGenericos(clave, valor))
    }
  })

  return { campos, fechas, avisos }
}

const detallesErrorApi = computed(() =>
  requestStore.errorEnvio?.status === 400
    ? presentarDetallesApi(requestStore.errorEnvio.detalles)
    : presentarDetallesApi(null),
)

const resumenCambiosEdicion = computed(() => requestStore.resumenDeCambios)

/** Devuelve el nombre que se muestra en filas y etiquetas de controles. */
function nombreCompleto(persona) {
  return `${persona.apellido}, ${persona.nombre}`
}



/** Capitaliza visualmente el menú sin alterar el dato compartido. */
function nombreMenu(tipoMenu) {
  const nombre = tipoMenu?.nombre
  if (!nombre) return 'Sin tipo de menú'
  return nombre.charAt(0).toLocaleUpperCase('es-AR') + nombre.slice(1)
}

/** Presenta la condición real del servidor con tilde en «Excepción». */
function presentarCondicion(condicion) {
  return condicion === 'Excepcion' ? 'Excepción' : condicion
}

/** Devuelve las clases accesibles asociadas a la condición estimada o definitiva. */
function clasesCondicion(condicion) {
  return presentarCondicion(condicion) === 'Regular'
    ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
    : 'border-amber-200 bg-amber-50 text-amber-900'
}

/** Confirma la carga o guarda la edición y borra la búsqueda al registrar. */
async function confirmarPedido() {
  if (modoEdicion.value) return guardarCambiosEdicion()
  const respuesta = await requestStore.confirmarPedido()
  if (respuesta) buscadorResidentesRef.value?.limpiarBusqueda()
}

/** Guarda los cambios y actualiza el detalle antes de navegar a su ficha. */
async function guardarCambiosEdicion() {
  if (!requestStore.puedeGuardarEdicion || !pedidoElegibilidad.value.permitido) return
  const id = requestStore.pedidoId
  const respuesta = await requestStore.guardarEdicion()
  if (respuesta) {
    await detailStore.cargar(id, { forzar: true })
    authStore.mostrarAviso('Pedido actualizado.', 'success')
    await router.push(rutaDetallePedido(id))
    return
  }

  const error = requestStore.errorEnvio
  if (error?.status === 409 && requestStore.conflictoSolicitud?.tipo !== 'residentes') {
    requestStore.salirDeEdicion()
    await detailStore.cargar(id, { forzar: true })
    authStore.mostrarAviso(error.message, 'error')
    await router.push(rutaDetallePedido(id))
  } else if (requestStore.conflictoSolicitud?.tipo === 'residentes') {
    await detailStore.cargar(id, { forzar: true })
  }
}

/** Lleva el foco al resultado recién registrado para anunciarlo a quien confirmó.
 *
 * @param {object|null} respuesta Respuesta guardada del POST o null al cerrar el panel.
 * @returns {Promise<void>} Se resuelve después de enfocar el encabezado.
 */
async function enfocarResultadoRegistrado(respuesta) {
  if (!respuesta) return
  await nextTick()
  tituloResultadoRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  tituloResultadoRef.value?.focus()
}

/** Enfoca y desplaza la pantalla al conflicto de carga recién recibido.
 *
 * @param {object|null} conflicto Conflicto normalizado del store.
 * @returns {Promise<void>} Se resuelve luego de enfocar su título.
 */
async function enfocarConflictoPedido(conflicto) {
  if (!conflicto) return
  await nextTick()
  tituloConflictoRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  tituloConflictoRef.value?.focus()
}

watch(() => requestStore.ultimaRespuesta, enfocarResultadoRegistrado)
watch(() => requestStore.conflictoSolicitud, enfocarConflictoPedido)

/** Carga el detalle y los catálogos antes de sembrar el borrador de edición.
 *
 * @param {{forzar?: boolean}} [opciones] Fuerza una recarga del pedido ante un reintento.
 * @returns {Promise<void>} Se resuelve al preparar la vista o registrar un error.
 */
async function prepararEdicion({ forzar = false } = {}) {
  if (!modoEdicion.value) return
  if (!idPedidoValido.value) {
    secuenciaCargaEdicion += 1
    idEdicionInicializado.value = null
    cargandoEdicion.value = false
    detailStore.limpiar()
    requestStore.salirDeEdicion()
    return
  }

  const id = Number(route.params.id)
  if (!forzar && idEdicionInicializado.value === id) return
  const secuencia = ++secuenciaCargaEdicion
  idEdicionInicializado.value = null
  requestStore.salirDeEdicion()
  cargandoEdicion.value = true

  try {
    await Promise.all([
      detailStore.cargar(id, { forzar }),
      requestStore.cargarDatosIniciales(),
      requestStore.cargarCupos(),
      requestStore.cargarTiposMenu(),
    ])
    if (secuencia !== secuenciaCargaEdicion || route.name !== 'request-edit') return
    if (
      detailStore.pedido?.id === id &&
      !detailStore.error &&
      !requestStore.errorPersonal &&
      !requestStore.errorCupos
    ) {
      requestStore.cargarParaEdicion(detailStore.pedido)
      edicionPermitidaAlEntrar.value = pedidoElegibilidad.value.permitido
      idEdicionInicializado.value = id
    }
  } finally {
    if (secuencia === secuenciaCargaEdicion) cargandoEdicion.value = false
  }
}

/** Reintenta la carga del pedido, del personal y de los cupos.
 *
 * @returns {Promise<void>} Se resuelve al finalizar el reintento.
 */
function reintentarCargaEdicion() {
  return prepararEdicion({ forzar: true })
}

/** Inicia las consultas originales del modo de carga sin alterar su flujo.
 *
 * @returns {void} No devuelve ningún valor.
 */
function iniciarModoCarga() {
  if (requestStore.modoEdicion) requestStore.salirDeEdicion()
  void requestStore.cargarDatosIniciales()
  void requestStore.cargarCupos()
  void requestStore.cargarTiposMenu()
}

watch(
  () => [route.name, route.params.id],
  ([nombreRuta], [nombreAnterior]) => {
    if (nombreAnterior === 'request-edit' && nombreRuta !== 'request-edit') {
      secuenciaCargaEdicion += 1
      idEdicionInicializado.value = null
      requestStore.salirDeEdicion()
    }
    if (nombreRuta === 'request-edit') void prepararEdicion()
    else if (nombreRuta === 'jefe-pedidos' && nombreAnterior !== 'jefe-pedidos') iniciarModoCarga()
  },
)
onMounted(() => {
  requestStore.actualizarAhora()
  if (modoEdicion.value) void prepararEdicion()
  else iniciarModoCarga()
  temporizadorReloj = setInterval(() => {
    requestStore.actualizarAhora()
    ahoraEdicion.value = new Date()
  }, 45000)
})

onUnmounted(() => {
  if (requestStore.modoEdicion) requestStore.salirDeEdicion()
  if (temporizadorReloj) clearInterval(temporizadorReloj)
})
</script>

<template>
  <section
    class="mx-auto grid w-full max-w-360 gap-5 sm:gap-6"
    aria-labelledby="titulo-carga-pedidos"
  >
    <section v-if="modoEdicion && (cargandoEdicion || (idPedidoValido && !errorCargaEdicion && idEdicionInicializado !== Number(route.params.id)))" class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-live="polite">
      <LoadingSpinner etiqueta="Cargando el pedido y los datos del sector…" />
    </section>
    <section v-else-if="pedidoNoEncontrado" class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" role="status" aria-labelledby="titulo-edicion-no-encontrada">
      <div class="grid gap-2">
        <h2 id="titulo-edicion-no-encontrada" class="m-0 text-xl font-bold text-slate-950">El pedido no existe</h2>
        <p class="m-0 text-sm text-slate-700">{{ idPedidoValido ? 'Puede que se haya eliminado o que el enlace no sea correcto.' : 'El identificador del pedido no es válido.' }}</p>
      </div>
      <RouterLink :to="rutaHistorialPedidos()" class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Volver al historial</RouterLink>
    </section>
    <section v-else-if="pedidoProhibido" class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" role="alert" aria-labelledby="titulo-edicion-prohibida">
      <div class="grid gap-2">
        <h2 id="titulo-edicion-prohibida" class="m-0 text-xl font-bold text-slate-950">Acceso denegado</h2>
        <p class="m-0 text-sm text-slate-700">{{ detailStore.error?.message || 'No tenés permiso para consultar este pedido.' }}</p>
      </div>
      <RouterLink :to="rutaHistorialPedidos()" class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Volver al historial</RouterLink>
    </section>
    <section v-else-if="modoEdicion && errorCargaEdicion" class="grid gap-3">
      <ApiErrorNotice :error="errorCargaEdicion" :accion-reintentar="reintentarCargaEdicion" siempre-reintentar />
      <RouterLink :to="rutaHistorialPedidos()" class="inline-flex min-h-11 w-fit cursor-pointer items-center text-sm font-semibold text-blue-800 underline">Volver al historial</RouterLink>
    </section>
    <template v-if="!modoEdicion || idEdicionInicializado === Number(route.params.id)">
    <section
      v-if="bloqueoInicialEdicion"
      class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
      role="status"
      aria-live="polite"
    >
      <p class="m-0 text-sm font-medium text-slate-800">{{ mensajePedidoNoEditable }}</p>
      <RouterLink :to="rutaDetallePedido(requestStore.pedidoId)" class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Volver al pedido</RouterLink>
    </section>
    <header v-if="!modoEdicion || !bloqueoInicialEdicion" class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
      <div
        class="flex flex-col gap-4 md:flex-row md:items-center md:justify-between"
      >
        <div>
          <p class="mb-1 text-sm font-semibold uppercase tracking-wide text-blue-800">
            Jefe de Servicio
          </p>
          <h1 id="titulo-carga-pedidos" class="text-2xl font-bold text-slate-950 sm:text-3xl">
            {{ modoEdicion ? `Editar pedido del ${obtenerDiaSemanaCorto(requestStore.fechaPedido)} ${formatearFecha(requestStore.fechaPedido)}` : 'Carga de pedidos' }}
          </h1>
          <p v-if="!modoEdicion" class="mt-2 text-sm text-slate-600">
            Seleccioná las comidas de cada persona del sector. El sector se toma de tu sesión.
          </p>
        </div>
        <span
          v-if="requestStore.sectorId"
          class="inline-flex w-fit items-center rounded-full border border-blue-200 bg-blue-50 px-3.5 py-2 text-sm font-semibold text-blue-900"
        >
          Sector: {{ sectorNombre }}
        </span>
        <RouterLink
          v-if="!modoEdicion"
          :to="{ name: 'jefe-personal-sector' }"
          class="inline-flex min-h-11 w-fit cursor-pointer items-center justify-center rounded-xl border border-blue-200 bg-white px-4 py-2 text-sm font-semibold text-blue-800 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
        >
          Gestionar personal del sector
        </RouterLink>
        <div v-if="modoEdicion" class="mt-3 flex flex-wrap items-center gap-3">
          <RequestStatusBadge :estado="detailStore.pedido?.estado" />
          <p v-if="pedidoElegibilidad.permitido && fechaLimiteEdicion" class="m-0 text-sm font-medium text-slate-700">
            Podés modificarlo hasta el {{ fechaLimiteEdicion }}.
          </p>
        </div>
      </div>
    </header>

    <section
      v-if="requestStore.conflictoSolicitud && (!modoEdicion || requestStore.conflictoSolicitud.tipo === 'residentes')"
      class="grid gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-red-800 shadow-sm sm:p-5"
      role="alert"
      aria-live="polite"
      aria-labelledby="titulo-conflicto-pedido"
    >
      <div class="flex flex-wrap items-start justify-between gap-3">
        <h2
          id="titulo-conflicto-pedido"
          ref="tituloConflictoRef"
          tabindex="-1"
          class="text-base font-bold focus:outline-none"
        >
          {{ requestStore.conflictoSolicitud.mensaje }}
        </h2>
        <button
          type="button"
          class="min-h-11 min-w-20 cursor-pointer rounded-xl border border-red-300 bg-white px-4 py-2 text-sm font-semibold text-red-900 hover:bg-red-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-800 disabled:cursor-not-allowed"
          @click="requestStore.limpiarConflictoSolicitud()"
        >
          Cerrar
        </button>
      </div>

      <template v-if="requestStore.conflictoSolicitud.tipo === 'fechas'">
        <div
          class="max-h-80 overflow-x-hidden overflow-y-auto rounded-lg border border-red-200 bg-white"
          tabindex="0"
          role="region"
          aria-label="Fechas con pedidos existentes"
        >
          <ul class="grid divide-y divide-slate-200">
            <li
              v-for="fila in requestStore.conflictoSolicitud.fechas"
              :key="fila.fecha"
              class="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5 sm:px-4"
            >
              <span class="text-sm font-medium text-slate-900">
                {{ obtenerDiaSemanaCorto(fila.fecha) }} {{ formatearFecha(fila.fecha) }}
              </span>
              <RouterLink
                :to="rutaEdicionPedido(fila.request_id)"
                class="inline-flex min-h-11 cursor-pointer items-center rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-sm font-semibold text-blue-900 hover:bg-blue-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-800"
              >
                Editar pedido
              </RouterLink>
            </li>
          </ul>
        </div>
        <p class="text-sm text-red-900">
          Podés editar el pedido existente de esas fechas o cambiar el período y confirmar de nuevo.
        </p>
      </template>

      <template v-else-if="requestStore.conflictoSolicitud.tipo === 'residentes'">
        <ul class="grid gap-2">
          <li
            v-for="(fila, indice) in requestStore.conflictoSolicitud.residentes"
            :key="`${fila.fecha}-${fila.persona.id}-${fila.tipo_comida}-${fila.sector.id ?? indice}`"
            class="rounded-lg border border-red-200 bg-white px-3 py-2 text-sm text-slate-900 sm:px-4"
          >
            {{ fila.persona.apellido }}, {{ fila.persona.nombre }}: {{ fila.tipo_comida }} el
            {{ formatearFecha(fila.fecha) }} ya está asignada en {{ fila.sector.nombre }}.
          </li>
        </ul>
        <p class="text-sm text-red-900">{{ modoEdicion ? 'Quitá esas comidas del pedido y guardá de nuevo.' : 'Quitá esas comidas de la selección y confirmá de nuevo.' }}</p>
      </template>
    </section>

    <section
      v-if="!modoEdicion && requestStore.resultadoDefinitivo"
      class="grid gap-4 rounded-2xl border border-blue-200 bg-white p-5 shadow-sm sm:p-6"
      role="status"
      aria-live="polite"
      aria-labelledby="titulo-pedido-registrado"
    >
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2
            id="titulo-pedido-registrado"
            ref="tituloResultadoRef"
            tabindex="-1"
            class="text-xl font-bold text-slate-950 focus:outline-none"
          >
            Pedido registrado
          </h2>
          <p class="mt-1 text-sm text-slate-700">
            Se registraron {{ requestStore.resultadoDefinitivo.total }} pedidos.
          </p>
        </div>
        <button
          type="button"
          class="min-h-11 cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed"
          aria-label="Cerrar el resultado del pedido registrado"
          @click="requestStore.cerrarResultado()"
        >
          Cerrar resultado
        </button>
      </div>
      <div
        class="max-h-96 overflow-y-auto rounded-xl border border-slate-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
        tabindex="0"
        role="region"
        aria-label="Pedidos registrados y condiciones definitivas"
      >
        <details
          v-for="pedido in requestStore.resultadoDefinitivo.pedidos"
          :key="pedido.id"
          class="border-b border-slate-200 last:border-b-0"
        >
          <summary
            class="grid min-h-14 cursor-pointer gap-2 px-3 py-3 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-inset focus-visible:outline-blue-700 sm:grid-cols-[minmax(7rem,0.7fr)_minmax(0,2fr)] sm:items-center sm:px-4"
          >
            <span class="font-semibold text-slate-950">{{
              formatearFecha(pedido.fecha_pedido)
            }}</span>
            <span class="flex flex-wrap gap-x-3 gap-y-1 text-sm text-slate-700">
              <span v-for="fila in pedido.porComida" :key="fila.comida">
                {{ fila.comida }}: {{ fila.solicitadas }} (R {{ fila.regulares }} · E
                {{ fila.excepciones }})
              </span>
            </span>
          </summary>
          <ul class="grid gap-2 border-t border-slate-200 bg-slate-50 p-3 text-sm sm:grid-cols-2">
            <li
              v-for="(solicitud, indice) in pedido.items"
              :key="`${pedido.id}-${solicitud.id ?? indice}`"
              class="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-white px-3 py-2"
            >
              <span class="text-slate-800">
                {{ nombreCompleto(solicitud.persona) }} · {{ solicitud.tipo_comida?.nombre }} ·
                {{ nombreMenu(solicitud.tipo_menu) }}
              </span>
              <span
                class="inline-flex min-h-7 items-center gap-1 rounded-full border px-2 py-1 text-sm font-semibold"
                :class="clasesCondicion(solicitud.condicion)"
              >
                <svg
                  v-if="presentarCondicion(solicitud.condicion) === 'Regular'"
                  class="size-4"
                  viewBox="0 0 20 20"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  aria-hidden="true"
                >
                  <path stroke-linecap="round" stroke-linejoin="round" d="m4 10 4 4 8-8" />
                </svg>
                <svg
                  v-else
                  class="size-4"
                  viewBox="0 0 20 20"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  aria-hidden="true"
                >
                  <path stroke-linecap="round" d="M10 6v5m0 3h.01M3 17h14L10 3 3 17Z" />
                </svg>
                {{ presentarCondicion(solicitud.condicion) }}
              </span>
            </li>
          </ul>
        </details>
      </div>
    </section>

    <div v-if="(!modoEdicion || idEdicionInicializado === Number(route.params.id)) && (!modoEdicion || !bloqueoInicialEdicion)" class="grid gap-5 xl:grid-cols-[minmax(0,1.65fr)_minmax(19rem,0.9fr)] xl:items-start">
      <aside
        class="contents xl:sticky xl:top-4 xl:col-start-2 xl:row-start-1 xl:row-span-2 xl:flex xl:max-h-[calc(100vh-2rem)] xl:flex-col xl:self-start xl:overflow-hidden xl:rounded-2xl xl:border xl:border-slate-200 xl:bg-white xl:p-4 xl:shadow-sm"
      >
        <div
          class="order-1 min-w-0 xl:order-0 xl:min-h-0 xl:flex-1 xl:overflow-y-auto xl:overflow-x-hidden"
          tabindex="0"
          role="region"
          :aria-label="modoEdicion ? 'Cupo del pedido; área desplazable' : 'Período, cupo y días del pedido; área desplazable'"
        >
          <div class="grid min-w-0 content-start gap-4">
            <div
              class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
            >
              <RequestPeriodPanel v-if="!modoEdicion" :detalles-error-api="detallesErrorApi" />
            </div>

            <RequestQuotaPanel :modo-edicion="modoEdicion" />
          </div>
        </div>

        <form
          class="order-4 grid shrink-0 gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6 xl:order-0 xl:rounded-none xl:border-0 xl:border-t xl:border-slate-200 xl:bg-white xl:px-0 xl:pb-0 xl:pt-4 xl:shadow-none"
          novalidate
            :aria-label="modoEdicion ? 'Guardar cambios del pedido' : 'Confirmación del pedido'"
          @submit.prevent="confirmarPedido"
        >
          <div class="grid gap-3 border-b border-slate-200 pb-4" :aria-label="modoEdicion ? 'Resumen de cambios' : 'Resumen del pedido'">
            <h2 class="text-base font-bold text-slate-950">{{ modoEdicion ? 'Resumen de cambios' : 'Resumen del pedido' }}</h2>
            <dl class="grid gap-2 text-sm text-slate-700">
              <div v-if="!modoEdicion" class="flex items-center justify-between gap-3">
                <dt>Días a registrar</dt>
                <dd class="font-semibold text-slate-950">
                  {{ requestStore.fechasParaCrear.length }}
                </dd>
              </div>
              <div class="flex items-center justify-between gap-3">
                <dt>Solicitudes en total</dt>
                <dd class="font-semibold text-slate-950">
                  {{ modoEdicion ? requestStore.solicitudesOrdenadas.length : requestStore.fechasParaCrear.length * requestStore.solicitudesOrdenadas.length }}
                </dd>
              </div>
              <div v-if="modoEdicion" class="flex items-center justify-between gap-3">
                <dt>Cambios</dt>
                <dd class="font-semibold text-slate-950">{{ resumenCambiosEdicion.agregadas.length }} agregadas · {{ resumenCambiosEdicion.quitadas.length }} quitadas</dd>
              </div>
            </dl>
            <button
              type="submit"
              class="min-h-12 w-full cursor-pointer rounded-xl bg-blue-800 px-5 py-3 text-base font-semibold text-white transition-colors duration-150 hover:bg-blue-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:bg-slate-400 md:w-fit xl:w-full"
              :disabled="modoEdicion ? (!requestStore.puedeGuardarEdicion || !pedidoElegibilidad.permitido) : !requestStore.puedeConfirmar"
              :aria-busy="requestStore.enviandoPedido"
            >
              {{ requestStore.enviandoPedido ? (modoEdicion ? 'Guardando cambios…' : 'Enviando pedido…') : (modoEdicion ? 'Guardar cambios' : 'Confirmar pedido') }}
            </button>
            <p v-if="modoEdicion && !pedidoElegibilidad.permitido" class="text-sm text-slate-700" role="status">{{ mensajePedidoNoEditable }}</p>
            <p v-else-if="modoEdicion && !requestStore.solicitudesOrdenadas.length" class="text-sm text-slate-700" role="status">Para quitar todas las comidas, eliminá el pedido</p>
            <p v-else-if="modoEdicion && !requestStore.hayCambios" class="text-sm text-slate-700" role="status">No hay cambios para guardar</p>
            <RouterLink v-if="modoEdicion" :to="rutaDetallePedido(requestStore.pedidoId)" class="inline-flex min-h-11 w-fit cursor-pointer items-center rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100">Cancelar</RouterLink>
            <p
              v-if="
                requestStore.motivoBloqueoConfirmacion &&
                requestStore.solicitudesOrdenadas.length > 0
              "
              class="text-sm text-slate-700"
              role="status"
            >
              {{ requestStore.motivoBloqueoConfirmacion }}
            </p>
          </div>
          <div v-if="modoEdicion && [403, 404].includes(requestStore.errorEnvio?.status)" class="grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4" role="alert">
            <p class="m-0 text-sm text-slate-800">{{ requestStore.errorEnvio.message }}</p>
            <RouterLink :to="rutaHistorialPedidos()" class="inline-flex min-h-11 w-fit cursor-pointer items-center text-sm font-semibold text-blue-800 underline">Volver al historial</RouterLink>
          </div>
          <ApiErrorNotice
            v-else-if="requestStore.errorEnvio"
            :error="requestStore.errorEnvio"
            :accion-reintentar="modoEdicion ? guardarCambiosEdicion : requestStore.confirmarPedido"
          />
          <ul v-if="modoEdicion && detallesErrorApi.fechas.length" class="grid gap-2 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-800" aria-label="Fechas informadas por la API"><li v-for="(fecha, indice) in detallesErrorApi.fechas" :key="`fecha-api-${indice}`">{{ fecha }}</li></ul>
          <ul
            v-if="detallesErrorApi.avisos.length"
            class="grid gap-2 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-800"
            aria-label="Otros detalles de validación informados por la API"
          >
            <li v-for="(mensaje, indice) in detallesErrorApi.avisos" :key="`aviso-api-${indice}`">
              {{ mensaje }}
            </li>
          </ul>
        </form>
      </aside>

      <section
        class="order-2 grid gap-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6 xl:col-start-1 xl:row-start-1"
        aria-labelledby="titulo-borrador"
      >
        <ResidentSearchPanel ref="buscadorResidentesRef" />

        <RequestPeopleGrid :modo-edicion="modoEdicion" />
      </section>

      <RequestPreviewPanel v-if="!modoEdicion" />
    </div>
    </template>
  </section>
</template>
