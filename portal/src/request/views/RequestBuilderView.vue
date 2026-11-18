<script setup>
/** Presenta el borrador de comidas del sector y permite incorporar Residentes. */
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import RequestStatusBadge from '@/request/components/RequestStatusBadge.vue'
import { COMIDAS_PEDIDO } from '@/request/constants'
import { esIdPedidoValido } from '@/request/detail'
import { rutaDetallePedido, rutaEdicionPedido, rutaHistorialPedidos } from '@/request/routes'
import {
  crearFechaLocal,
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
const comidas = COMIDAS_PEDIDO
const textoBusqueda = ref('')
const tituloResultadoRef = ref(null)
const tituloConflictoRef = ref(null)
const debounceMs = 350
let temporizadorBusqueda = null
let temporizadorReloj = null

const residentesAgregadosIds = computed(
  () => new Set(requestStore.residentesAgregados.map((persona) => persona.id)),
)
const sectorNombre = computed(() => authStore.usuario?.sector?.nombre ?? '')
const fechaLimiteTexto = computed(() => {
  const limite = requestStore.limiteFechaInicio
  if (!limite) return ''
  const fecha = `${String(limite.getDate()).padStart(2, '0')}/${String(limite.getMonth() + 1).padStart(2, '0')}/${limite.getFullYear()}`
  const hora = `${String(limite.getHours()).padStart(2, '0')}:${String(limite.getMinutes()).padStart(2, '0')}`
  return `Podés cargar este pedido hasta el ${fecha} a las ${hora}.`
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
      .filter((fecha) => fecha.startsWith(`${clave}-`))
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
    const fechaMes = crearFechaLocal(`${clave}-01`)

    return {
      clave,
      encabezado: formatoMes.format(fechaMes),
      celdasVacias: Array.from({ length: desplazamiento }, (_, indice) => indice),
      dias,
    }
  })
})
const diasSemana = ['L', 'M', 'X', 'J', 'V', 'S', 'D']

/** Capitaliza solo la primera letra de un encabezado localizado. */
function capitalizarInicio(texto) {
  return texto ? texto.charAt(0).toLocaleUpperCase('es-AR') + texto.slice(1) : ''
}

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

/** Uniforma visualmente los nombres de tipos de personal recibidos de distintas consultas.
 *
 * @param {string|undefined} nombre Nombre registrado en la ficha.
 * @returns {string} Nombre con iniciales en mayúscula, solo para presentación.
 */
function nombreTipoPersonal(nombre) {
  return String(nombre ?? '')
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map(
      (palabra) =>
        palabra.charAt(0).toLocaleUpperCase('es-AR') + palabra.slice(1).toLocaleLowerCase('es-AR'),
    )
    .join(' ')
}

/** Convierte el nombre canónico de una comida en un fragmento de id HTML. */
function idComida(comida) {
  return comida.toLocaleLowerCase('es-AR')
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

/** Ejecuta una búsqueda paginada usando el texto que está en el único campo. */
function cambiarPaginaResidentes(pagina) {
  return requestStore.buscarResidentes(textoBusqueda.value, pagina)
}

/** Confirma la carga o guarda la edición y borra la búsqueda al registrar. */
async function confirmarPedido() {
  if (modoEdicion.value) return guardarCambiosEdicion()
  const respuesta = await requestStore.confirmarPedido()
  if (respuesta) textoBusqueda.value = ''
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

watch(textoBusqueda, (valor) => {
  if (temporizadorBusqueda) clearTimeout(temporizadorBusqueda)
  requestStore.limpiarBusquedaResidentes()
  if (!valor.trim()) return
  temporizadorBusqueda = setTimeout(() => {
    void requestStore.buscarResidentes(valor, 1)
  }, debounceMs)
})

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
  if (temporizadorBusqueda) clearTimeout(temporizadorBusqueda)
  if (temporizadorReloj) clearInterval(temporizadorReloj)
  requestStore.limpiarBusquedaResidentes()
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
              <section v-if="!modoEdicion" class="grid gap-4 xl:order-1" aria-labelledby="titulo-periodo">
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
                v-if="!modoEdicion && requestStore.periodicidad !== 'diaria' && requestStore.fechasPeriodo.length"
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
                <div class="grid gap-2 md:grid-cols-2 xl:grid-cols-1">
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
                      class="flex flex-wrap gap-x-2 text-[13px] text-slate-600"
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
        <section class="grid gap-4" aria-labelledby="titulo-residentes">
          <div>
            <h2 id="titulo-residentes" class="text-xl font-bold text-slate-950">
              Agregar Residentes
            </h2>
            <p id="ayuda-busqueda-residentes" class="mt-1 text-sm text-slate-700">
              Buscá por DNI o por nombre y apellido. Los Residentes se incorporan al borrador, no se
              crean ni modifican.
            </p>
          </div>

          <div class="grid gap-1.5">
            <label for="busqueda-residentes" class="text-sm font-semibold text-slate-900"
              >DNI o nombre y apellido</label
            >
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
            <span v-else id="error-validacion-residentes" class="sr-only"
              >Sin errores de validación.</span
            >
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
            class="grid gap-3 md:grid-cols-2"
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
                  <span
                    class="inline-flex rounded-full bg-slate-200 px-2.5 py-1 font-medium text-slate-800"
                    >{{ nombreMenu(persona.tipo_menu) }}</span
                  >
                </p>
              </div>
              <button
                type="button"
                class="min-h-11 shrink-0 cursor-pointer rounded-xl border px-4 py-2.5 text-sm font-semibold transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-60"
                :class="
                  residentesAgregadosIds.has(persona.id)
                    ? 'border-slate-400 bg-white text-slate-800 hover:bg-slate-100'
                    : 'border-blue-800 bg-blue-800 text-white hover:bg-blue-900'
                "
                :disabled="requestStore.haySolicitudEnCurso || !persona.activo"
                :aria-label="
                  residentesAgregadosIds.has(persona.id)
                    ? `Quitar a ${nombreCompleto(persona)} del pedido`
                    : `Agregar a ${nombreCompleto(persona)} al pedido`
                "
                @click="
                  residentesAgregadosIds.has(persona.id)
                    ? requestStore.quitarResidente(persona.id)
                    : requestStore.agregarResidente(persona)
                "
              >
                {{
                  residentesAgregadosIds.has(persona.id) ? 'Quitar del pedido' : 'Agregar al pedido'
                }}
              </button>
            </article>
          </div>
          <EmptyState
            v-else-if="
              requestStore.busquedaResidentesRealizada &&
              !requestStore.errorValidacionBusqueda &&
              !requestStore.errorBusquedaResidentes
            "
            titulo="No se encontraron residentes"
            descripcion="Probá con otro DNI, nombre o apellido."
          />
          <div
            v-if="requestStore.paginasResidentes > 1 && !requestStore.cargandoBusquedaResidentes"
            class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4"
            aria-label="Paginación de resultados de Residentes"
          >
            <p class="text-sm text-slate-700">
              Página {{ requestStore.paginaResidentes }} de {{ requestStore.paginasResidentes }} ·
              {{ requestStore.totalResidentes }} resultados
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
                :disabled="
                  requestStore.haySolicitudEnCurso ||
                  requestStore.paginaResidentes >= requestStore.paginasResidentes
                "
                @click="cambiarPaginaResidentes(requestStore.paginaResidentes + 1)"
              >
                Siguiente
              </button>
            </div>
          </div>
        </section>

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
      </section>

      <section
        v-if="!modoEdicion"
        class="order-3 grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6 xl:col-start-1 xl:row-start-2"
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
    </div>
    </template>
  </section>
</template>
