<script setup>
/** Lista y permite buscar personal fijo activo del sector del Jefe autenticado. */
import { computed, onMounted, reactive, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useRequestStore } from '@/stores/request'
import { eliminarPersonal, listarPersonalDelSector } from '@/services/personnel'
import ApiErrorNotice from '@/components/alert/ApiErrorNotice.vue'
import LoadingSpinner from '@/components/loader/LoadingSpinner.vue'
import EmptyState from '@/components/alert/EmptyState.vue'
import ConfirmModal from '@/components/modal/ConfirmModal.vue'
import PersonnelFormModal from '@/personnel/components/PersonnelFormModal.vue'

const authStore = useAuthStore()
const requestStore = useRequestStore()
const sector = computed(() => authStore.usuario?.sector)
const filtros = reactive({ dni: '', q: '' })
const paginaActual = ref(1)
const resultado = ref({ items: [], total: 0, pagina: 1, paginas: 1, por_pagina: 25 })
const cargando = ref(false)
const errorCarga = ref(null)
const formularioAbierto = ref(false)
const personaSeleccionada = ref(null)
const mensajeGuardado = ref('')
const personaAEliminar = ref(null)
const eliminando = ref(false)
const errorAccion = ref(null)

/** Consulta la página y los filtros actuales para el sector de la sesión. */
async function cargarPersonal() {
  if (!sector.value?.id) {
    errorCarga.value = {
      status: 403,
      mensaje: 'Tu usuario no tiene un sector asignado. Contactá al Administrador.',
    }
    return
  }

  cargando.value = true
  errorCarga.value = null
  try {
    resultado.value = await listarPersonalDelSector(sector.value.id, {
      page: paginaActual.value,
      dni: filtros.dni.trim(),
      q: filtros.q.trim(),
    })
  } catch (error) {
    errorCarga.value = {
      ...error,
      status: error?.status ?? 0,
      mensaje: error?.mensaje ?? error?.message ?? 'No se pudo cargar el personal del sector.',
    }
  } finally {
    cargando.value = false
  }
}

/** Reinicia la paginación al aplicar una búsqueda nueva. */
function buscar() {
  paginaActual.value = 1
  void cargarPersonal()
}

/** Cambia la página conservando los filtros aplicados. */
function cambiarPagina(pagina) {
  if (pagina < 1 || pagina > resultado.value.paginas || pagina === paginaActual.value) return
  paginaActual.value = pagina
  void cargarPersonal()
}

/** Abre el formulario vacío para dar de alta una ficha. */
function agregarPersonal() {
  personaSeleccionada.value = null
  mensajeGuardado.value = ''
  formularioAbierto.value = true
}

/** Abre el formulario con los datos actuales de la ficha seleccionada. */
function editarPersonal(persona) {
  personaSeleccionada.value = persona
  mensajeGuardado.value = ''
  formularioAbierto.value = true
}

/** Cierra el formulario y actualiza el listado luego de guardar. */
async function finalizarGuardado() {
  formularioAbierto.value = false
  requestStore.invalidarPersonalDelSector()
  mensajeGuardado.value = personaSeleccionada.value ? 'Los cambios se guardaron correctamente.' : 'La ficha se creó correctamente.'
  if (!personaSeleccionada.value) paginaActual.value = 1
  await cargarPersonal()
  personaSeleccionada.value = null
}

/** Abre la confirmación para eliminar o desactivar la ficha elegida. */
function solicitarEliminacion(persona) {
  personaAEliminar.value = persona
  errorAccion.value = null
  mensajeGuardado.value = ''
}

/** Ejecuta la baja y comunica si el registro se eliminó o se desactivó por su historial. */
async function confirmarEliminacion() {
  if (!personaAEliminar.value || eliminando.value) return
  const persona = personaAEliminar.value
  eliminando.value = true
  errorAccion.value = null
  try {
    const respuesta = await eliminarPersonal(persona.id)
    requestStore.invalidarPersonalDelSector()
    mensajeGuardado.value = respuesta.eliminado
      ? `La ficha de ${persona.nombre} ${persona.apellido} se eliminó definitivamente.`
      : `${persona.nombre} ${persona.apellido} tenía historial asociado; se desactivó y ya no aparecerá en el listado.`
    personaAEliminar.value = null
    if (resultado.value.items.length === 1 && paginaActual.value > 1) {
      paginaActual.value -= 1
    }
    await cargarPersonal()
  } catch (error) {
    errorAccion.value = {
      ...error,
      status: error?.status ?? 0,
      mensaje: error?.mensaje ?? error?.message ?? 'No se pudo eliminar la ficha.',
    }
  } finally {
    eliminando.value = false
  }
}

onMounted(cargarPersonal)
</script>

<template>
  <section class="mx-auto max-w-304 text-slate-900" aria-labelledby="personal-titulo">
    <header class="mb-6 flex items-end justify-between gap-4 max-md:items-start max-md:flex-col">
      <div>
        <p class="mb-1 text-sm font-bold uppercase tracking-[.06em] text-blue-700">Carga de pedidos</p>
        <h1 id="personal-titulo" class="m-0 text-[clamp(1.6rem,4vw,2.1rem)] tracking-[-.03em]">Personal del sector</h1>
        <p v-if="sector?.nombre" class="mt-1 mb-0 text-slate-500">{{ sector.nombre }}</p>
      </div>
      <div class="flex items-center gap-3 max-md:flex-wrap">
        <button class="min-h-11 cursor-pointer rounded-md bg-blue-700 px-4 py-2 font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-55" type="button" @click="agregarPersonal">Agregar personal</button>
        <RouterLink class="inline-flex min-h-11 cursor-pointer items-center text-sm font-semibold text-blue-700 hover:underline" :to="{ name: 'jefe-pedidos' }">
          Volver a carga de pedidos
        </RouterLink>
      </div>
    </header>

    <form class="mb-5 flex flex-wrap items-end gap-3.5 rounded-xl border border-slate-200 bg-white p-4 max-md:items-stretch" role="search" @submit.prevent="buscar">
      <label class="grid flex-[1_1_13rem] gap-1 text-sm font-semibold text-slate-700 max-md:basis-full">
        <span>Nombre o apellido</span>
        <input v-model="filtros.q" class="min-h-11 w-full rounded-md border border-slate-300 px-3 py-2 text-slate-900 focus:border-blue-600 focus:outline-3 focus:outline-blue-200" type="search" autocomplete="off" placeholder="Ej.: María Pérez" />
      </label>
      <label class="grid flex-[1_1_13rem] gap-1 text-sm font-semibold text-slate-700 max-md:basis-full">
        <span>DNI</span>
        <input v-model="filtros.dni" class="min-h-11 w-full rounded-md border border-slate-300 px-3 py-2 text-slate-900 focus:border-blue-600 focus:outline-3 focus:outline-blue-200" type="search" inputmode="numeric" autocomplete="off" placeholder="Ej.: 30123456" />
      </label>
      <div class="flex gap-2.5 max-md:w-full">
        <button class="min-h-11 rounded-md bg-blue-700 px-4 py-2 font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-55 max-md:flex-1" type="submit" :disabled="cargando">Buscar</button>
        <button
          v-if="filtros.q || filtros.dni"
          class="min-h-11 cursor-pointer rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-55 max-md:flex-1"
          type="button"
          :disabled="cargando"
          @click="filtros.q = ''; filtros.dni = ''; buscar()"
        >
          Limpiar
        </button>
      </div>
    </form>

    <p v-if="mensajeGuardado" class="mb-4 rounded-lg bg-emerald-50 px-4 py-3 text-emerald-700" role="status">{{ mensajeGuardado }}</p>
    <ApiErrorNotice :error="errorCarga" :accion-reintentar="cargarPersonal" siempre-reintentar />

    <div v-if="cargando" class="flex items-center gap-3 py-4 text-slate-600">
      <LoadingSpinner etiqueta="Cargando personal…" />
    </div>

    <template v-else-if="!errorCarga">
      <p class="text-sm text-slate-500" aria-live="polite">
        {{ resultado.total }} {{ resultado.total === 1 ? 'persona encontrada' : 'personas encontradas' }}
      </p>

      <EmptyState
        v-if="resultado.items.length === 0"
        titulo="No hay personal para mostrar"
        descripcion="Probá cambiar los criterios de búsqueda."
      />

      <template v-else>
        <div class="max-md:hidden overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table class="w-full border-collapse text-left">
            <caption class="sr-only">Personal activo asignado al sector</caption>
            <thead>
              <tr>
                <th class="border-b border-slate-200 bg-slate-50 px-4 py-3 text-sm uppercase tracking-wider text-slate-600" scope="col">DNI</th>
                <th class="border-b border-slate-200 bg-slate-50 px-4 py-3 text-sm uppercase tracking-wider text-slate-600" scope="col">Apellido y nombre</th>
                <th class="border-b border-slate-200 bg-slate-50 px-4 py-3 text-sm uppercase tracking-wider text-slate-600" scope="col">Tipo de menú</th>
                <th scope="col"><span class="sr-only">Acciones</span></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="persona in resultado.items" :key="persona.id">
                <td class="border-b border-slate-200 px-4 py-3">{{ persona.dni }}</td>
                <td class="border-b border-slate-200 px-4 py-3">{{ persona.apellido }}, {{ persona.nombre }}</td>
                <td class="border-b border-slate-200 px-4 py-3">{{ persona.tipo_menu?.nombre ?? 'Sin asignar' }}</td>
                <td class="border-b border-slate-200 px-4 py-3 text-right whitespace-nowrap">
                  <button type="button" class="mr-2 min-h-11 cursor-pointer rounded-md border border-blue-300 bg-blue-50 px-3 py-1.5 text-sm font-semibold text-blue-700 hover:bg-blue-100 disabled:cursor-not-allowed disabled:opacity-55" :disabled="eliminando" @click="editarPersonal(persona)">Editar</button>
                  <button type="button" class="min-h-11 cursor-pointer rounded-md border border-red-200 bg-red-50 px-3 py-1.5 text-sm font-semibold text-red-700 hover:bg-red-100 disabled:cursor-not-allowed disabled:opacity-55" :disabled="eliminando" @click="solicitarEliminacion(persona)">Eliminar</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <ul class="m-0 hidden list-none gap-3 p-0 max-md:grid" aria-label="Personal del sector">
          <li v-for="persona in resultado.items" :key="persona.id" class="rounded-xl border border-slate-200 bg-white p-4">
            <h2 class="mb-3 text-base font-semibold">{{ persona.apellido }}, {{ persona.nombre }}</h2>
            <dl class="m-0 grid gap-2">
              <div class="flex justify-between gap-3 text-sm"><dt class="text-slate-500">DNI</dt><dd class="m-0 text-right">{{ persona.dni }}</dd></div>
              <div class="flex justify-between gap-3 text-sm"><dt class="text-slate-500">Tipo de menú</dt><dd class="m-0 text-right">{{ persona.tipo_menu?.nombre ?? 'Sin asignar' }}</dd></div>
            </dl>
            <div class="mt-3 flex gap-2">
              <button type="button" class="min-h-11 flex-1 cursor-pointer rounded-md border border-blue-300 bg-blue-50 px-3 py-1.5 text-sm font-semibold text-blue-700 disabled:cursor-not-allowed disabled:opacity-55" :disabled="eliminando" @click="editarPersonal(persona)">Editar ficha</button>
              <button type="button" class="min-h-11 flex-1 cursor-pointer rounded-md border border-red-200 bg-red-50 px-3 py-1.5 text-sm font-semibold text-red-700 disabled:cursor-not-allowed disabled:opacity-55" :disabled="eliminando" @click="solicitarEliminacion(persona)">Eliminar ficha</button>
            </div>
          </li>
        </ul>

        <nav v-if="resultado.paginas > 1" class="mt-5 flex items-center justify-center gap-4 max-md:gap-2" aria-label="Páginas del listado">
          <button class="min-h-11 min-w-24 cursor-pointer rounded-md bg-blue-700 px-4 py-2 font-semibold text-white disabled:cursor-not-allowed disabled:opacity-55" type="button" :disabled="paginaActual <= 1 || cargando" @click="cambiarPagina(paginaActual - 1)">
            Anterior
          </button>
          <span class="text-center text-sm text-slate-600">Página {{ resultado.pagina }} de {{ resultado.paginas }}</span>
          <button class="min-h-11 min-w-24 cursor-pointer rounded-md bg-blue-700 px-4 py-2 font-semibold text-white disabled:cursor-not-allowed disabled:opacity-55" type="button" :disabled="paginaActual >= resultado.paginas || cargando" @click="cambiarPagina(paginaActual + 1)">
            Siguiente
          </button>
        </nav>
      </template>
    </template>

    <PersonnelFormModal
      v-if="formularioAbierto && sector?.id"
      :key="personaSeleccionada?.id ?? 'nueva'"
      :persona="personaSeleccionada"
      :sector-id="sector.id"
      @cancelar="formularioAbierto = false"
      @guardado="finalizarGuardado"
    />
    <ConfirmModal
      :abierto="Boolean(personaAEliminar)"
      :titulo="`¿Eliminar la ficha de ${personaAEliminar?.nombre ?? ''} ${personaAEliminar?.apellido ?? ''}?`"
      texto-confirmar="Eliminar ficha"
      :cargando="eliminando"
      @cancelar="personaAEliminar = null"
      @confirmar="confirmarEliminacion"
    >
      <span v-if="errorAccion" role="alert">{{ errorAccion.mensaje }}</span>
      <span v-else>Si la persona tiene solicitudes o entregas asociadas, el sistema conservará la ficha y la desactivará para mantener el historial. Si no tiene historial, se eliminará definitivamente.</span>
    </ConfirmModal>
  </section>
</template>
