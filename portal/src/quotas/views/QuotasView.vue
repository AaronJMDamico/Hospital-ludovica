<script setup>
/** Permite al Servicio de Alimentación consultar, crear y editar cupos. */
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import AsyncButton from '@/components/buttons/AsyncButton.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import BaseInput from '@/components/input/BaseInput.vue'
import { useFormValidation } from '@/composables/useFormValidation'
import { rango, requerido } from '@/services/validators'
import { actualizarCupo, crearCupo, listarCupos, listarSectoresActivos } from '@/services/quotas'

const comidas = ['Desayuno', 'Almuerzo', 'Merienda', 'Cena']
const sectores = ref([])
const cupos = ref([])
const total = ref(0)
const pagina = ref(1)
const paginas = ref(1)
const filtros = reactive({ sector: '', comida: '' })
const cargando = ref(false)
const errorCarga = ref(null)
const errorGuardar = ref(null)
const editandoId = ref(null)
const mostrarFormulario = ref(false)
const aviso = ref('')
const tituloAviso = ref('')
let temporizadorAviso = null
const formulario = reactive({ sector: '', comida: '', cantidad: '' })
const reglas = {
  sector: [requerido],
  comida: [requerido],
  cantidad: [
    requerido,
    rango(1, Number.MAX_SAFE_INTEGER),
    (valor) => Number.isInteger(Number(valor)) ? '' : 'Ingresá una cantidad entera.',
  ],
}
const validacion = useFormValidation(reglas)
const tituloFormulario = computed(() => editandoId.value ? 'Editar cupo' : 'Nuevo cupo')

/** Carga los sectores y la página actual de cupos. */
async function cargarDatos() {
  cargando.value = true
  errorCarga.value = null
  try {
    const [listaSectores, respuesta] = await Promise.all([
      listarSectoresActivos(),
      listarCupos({ ...filtros, page: pagina.value }),
    ])
    sectores.value = listaSectores
    cupos.value = respuesta.items ?? []
    total.value = respuesta.total ?? 0
    paginas.value = respuesta.paginas ?? 1
  } catch (error) {
    errorCarga.value = error
  } finally {
    cargando.value = false
  }
}

/** Aplica filtros y vuelve a la primera página. */
function aplicarFiltros() {
  pagina.value = 1
  return cargarDatos()
}

/** Prepara el formulario para crear un cupo. */
function nuevoCupo() {
  editandoId.value = null
  Object.assign(formulario, { sector: '', comida: '', cantidad: '' })
  validacion.limpiarErrores()
  errorGuardar.value = null
  mostrarFormulario.value = true
}

/** Carga los datos seleccionados en el formulario de edición. */
function editarCupo(cupo) {
  editandoId.value = cupo.id
  Object.assign(formulario, {
    sector: String(cupo.sector.id),
    comida: cupo.comida,
    cantidad: String(cupo.cantidad),
  })
  validacion.limpiarErrores()
  errorGuardar.value = null
  mostrarFormulario.value = true
}

/** Conserva únicamente dígitos en la cantidad, incluso al pegar texto. */
function actualizarCantidad(valor) {
  formulario.cantidad = String(valor ?? '').replace(/\D/g, '')
  validacion.validarCambio('cantidad', formulario.cantidad)
}

/** Oculta el aviso anterior y programa su cierre automático a los cinco segundos. */
function mostrarAvisoTemporal(mensaje) {
  if (temporizadorAviso) clearTimeout(temporizadorAviso)
  aviso.value = mensaje
  temporizadorAviso = setTimeout(() => {
    aviso.value = ''
    temporizadorAviso = null
  }, 5000)
}

/** Bloquea teclas que no sean dígitos ni controles de edición del campo. */
function bloquearCaracterNoNumerico(evento) {
  if (evento.key.length === 1 && !/\d/.test(evento.key)) evento.preventDefault()
}

/** Valida y guarda el cupo, presentando los errores de campo del servidor. */
async function guardarCupo() {
  errorGuardar.value = null
  aviso.value = ''
  const valores = { ...formulario, cantidad: String(formulario.cantidad) }
  if (!validacion.validarFormulario(valores)) return

  const datos = {
    sector: Number(formulario.sector),
    comida: formulario.comida,
    cantidad: Number(formulario.cantidad),
  }
  try {
    if (editandoId.value) {
      await actualizarCupo(editandoId.value, datos)
      tituloAviso.value = 'Cupo actualizado'
      mostrarAvisoTemporal('El cupo se actualizó correctamente.')
    } else {
      await crearCupo(datos)
      tituloAviso.value = 'Cupo creado'
      mostrarAvisoTemporal('El cupo se creó correctamente.')
    }
    mostrarFormulario.value = false
    await cargarDatos()
  } catch (error) {
    const detalles = error?.detalles
    const traducidos = detalles && Object.fromEntries(Object.entries(detalles).map(([campo, mensaje]) => [
      campo,
      Array.isArray(mensaje) ? mensaje.join(' ') : String(mensaje),
    ]))
    if (!validacion.aplicarErroresServidor(traducidos)) errorGuardar.value = error
  }
}

/** Cambia la página solicitada si está dentro del rango disponible. */
function cambiarPagina(delta) {
  const siguiente = pagina.value + delta
  if (siguiente < 1 || siguiente > paginas.value) return
  pagina.value = siguiente
  return cargarDatos()
}

onMounted(cargarDatos)
onUnmounted(() => {
  if (temporizadorAviso) clearTimeout(temporizadorAviso)
})
</script>

<template>
  <section class="cupos-view" aria-labelledby="titulo-cupos">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p class="m-0 text-sm font-semibold uppercase tracking-wide text-blue-800">Servicio de Alimentación</p>
        <h1 id="titulo-cupos" class="mb-1 mt-2 text-3xl font-bold text-slate-900">Cupos por sector</h1>
        <p class="m-0 text-slate-600">Administrá las cantidades regulares por tipo de comida.</p>
      </div>
      <button v-if="!mostrarFormulario" class="min-h-11 cursor-pointer rounded-lg bg-blue-700 px-4 py-2.5 font-semibold text-white hover:bg-blue-800" type="button" @click="nuevoCupo">
        Crear cupo
      </button>
    </header>

    <BaseAlert v-if="aviso" class="mt-5" tipo="confirmacion" :titulo="tituloAviso">{{ aviso }}</BaseAlert>

    <section v-if="mostrarFormulario" class="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm" aria-labelledby="titulo-formulario">
      <div class="mb-4 flex items-center justify-between gap-3">
        <h2 id="titulo-formulario" class="m-0 text-xl font-bold text-slate-900">{{ tituloFormulario }}</h2>
      </div>
      <ApiErrorNotice
        :error="errorGuardar"
        titulo-conflicto="No se pudo completar porque ya hay un cupo para ese sector con esa comida"
      />
      <form class="grid gap-4 md:grid-cols-2 lg:grid-cols-3" @submit.prevent="guardarCupo">
        <div>
          <label for="cupo-sector" class="mb-1.5 block text-sm font-medium text-slate-900">Sector</label>
          <select id="cupo-sector" v-model="formulario.sector" class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" :aria-invalid="Boolean(validacion.errores.sector)" @blur="validacion.validarCampo('sector', formulario.sector)" @change="validacion.validarCambio('sector', formulario.sector)">
            <option value="">Seleccioná un sector</option>
            <option v-for="sector in sectores" :key="sector.id" :value="String(sector.id)">{{ sector.nombre }}</option>
          </select>
          <p v-if="validacion.errores.sector" class="mt-1 text-sm text-red-600">{{ validacion.errores.sector }}</p>
        </div>
        <div>
          <label for="cupo-comida" class="mb-1.5 block text-sm font-medium text-slate-900">Comida</label>
          <select id="cupo-comida" v-model="formulario.comida" class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm" :aria-invalid="Boolean(validacion.errores.comida)" @blur="validacion.validarCampo('comida', formulario.comida)" @change="validacion.validarCambio('comida', formulario.comida)">
            <option value="">Seleccioná una comida</option>
            <option v-for="comida in comidas" :key="comida" :value="comida">{{ comida }}</option>
          </select>
          <p v-if="validacion.errores.comida" class="mt-1 text-sm text-red-600">{{ validacion.errores.comida }}</p>
        </div>
        <BaseInput
          id="cupo-cantidad"
          :model-value="formulario.cantidad"
          label="Cantidad"
          type="text"
          inputmode="numeric"
          placeholder="Ej.: 20"
          required
          :error="validacion.errores.cantidad"
          @blur="validacion.validarCampo('cantidad', formulario.cantidad)"
          @keydown="bloquearCaracterNoNumerico"
          @update:model-value="actualizarCantidad"
        />
        <div class="flex flex-wrap gap-3 md:col-span-3">
          <AsyncButton :accion="guardarCupo" texto-carga="Guardando…">{{ editandoId ? 'Guardar cambios' : 'Crear cupo' }}</AsyncButton>
          <button class="min-h-11 cursor-pointer rounded-md border border-slate-300 bg-white px-4 py-2 font-semibold text-slate-700 hover:bg-slate-50" type="button" @click="mostrarFormulario = false">Cancelar</button>
        </div>
      </form>
    </section>

    <section class="mt-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm" aria-label="Filtros de cupos">
      <div class="grid gap-4 md:grid-cols-2 md:items-end lg:grid-cols-[1fr_1fr_auto]">
        <div>
          <label for="filtro-sector" class="mb-1.5 block text-sm font-medium text-slate-900">Sector</label>
          <select id="filtro-sector" v-model="filtros.sector" class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm">
            <option value="">Todos los sectores</option>
            <option v-for="sector in sectores" :key="sector.id" :value="String(sector.id)">{{ sector.nombre }}</option>
          </select>
        </div>
        <div>
          <label for="filtro-comida" class="mb-1.5 block text-sm font-medium text-slate-900">Comida</label>
          <select id="filtro-comida" v-model="filtros.comida" class="min-h-11 w-full cursor-pointer rounded-lg border border-slate-300 bg-slate-50 p-2.5 text-sm">
            <option value="">Todas las comidas</option>
            <option v-for="comida in comidas" :key="comida" :value="comida">{{ comida }}</option>
          </select>
        </div>
        <button class="min-h-11 cursor-pointer rounded-md border border-slate-300 px-4 py-2 font-semibold text-slate-700 hover:bg-slate-50" type="button" @click="aplicarFiltros">Filtrar</button>
      </div>
    </section>

    <div class="mt-5">
      <ApiErrorNotice :error="errorCarga" :accion-reintentar="cargarDatos" siempre-reintentar />
      <div v-if="cargando" class="py-8 text-center"><LoadingSpinner etiqueta="Cargando cupos…" /></div>
      <EmptyState v-else-if="!errorCarga && cupos.length === 0" class="mt-5" titulo="Todavía no hay cupos" descripcion="Probá cambiar los filtros o creá el primer cupo." />
      <div v-else-if="!errorCarga" class="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table class="w-full min-w-160 text-left text-sm text-slate-700">
          <thead class="bg-slate-50 text-sm uppercase tracking-wide text-slate-600"><tr><th class="px-5 py-3">Sector</th><th class="px-5 py-3">Comida</th><th class="px-5 py-3">Cantidad</th><th class="px-5 py-3">Fecha de creación</th><th class="px-5 py-3">Última modificación</th><th class="px-5 py-3"><span class="sr-only">Acciones</span></th></tr></thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="cupo in cupos" :key="cupo.id" class="hover:bg-slate-50">
              <td class="px-5 py-4 font-semibold text-slate-900">{{ cupo.sector.nombre }}</td>
              <td class="px-5 py-4">{{ cupo.comida }}</td>
              <td class="px-5 py-4">{{ cupo.cantidad }}</td>
              <td class="px-5 py-4">{{ cupo.fecha_creacion ? new Date(cupo.fecha_creacion).toLocaleString('es-AR') : 'Sin datos' }}</td>
              <td class="px-5 py-4">{{ cupo.fecha_modificacion ? new Date(cupo.fecha_modificacion).toLocaleString('es-AR') : 'Sin modificaciones' }}</td>
              <td class="px-5 py-4 text-right"><button class="min-h-11 cursor-pointer rounded px-3 py-2 text-sm font-semibold text-blue-700 underline hover:text-blue-900" type="button" @click="editarCupo(cupo)">Editar</button></td>
            </tr>
          </tbody>
        </table>
        <footer class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 px-5 py-3 text-sm text-slate-600">
          <span>{{ total }} cupos · Página {{ pagina }} de {{ paginas }}</span>
          <div class="flex gap-2">
            <button class="min-h-11 cursor-pointer rounded border border-slate-300 px-3 py-1.5 text-sm disabled:cursor-not-allowed disabled:opacity-50" type="button" :disabled="pagina <= 1 || cargando" @click="cambiarPagina(-1)">Anterior</button>
            <button class="min-h-11 cursor-pointer rounded border border-slate-300 px-3 py-1.5 text-sm disabled:cursor-not-allowed disabled:opacity-50" type="button" :disabled="pagina >= paginas || cargando" @click="cambiarPagina(1)">Siguiente</button>
          </div>
        </footer>
      </div>
    </div>
  </section>
</template>
