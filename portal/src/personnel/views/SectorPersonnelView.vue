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
  <section class="personal" aria-labelledby="personal-titulo">
    <header class="personal__cabecera">
      <div>
        <p class="personal__sobrelinea">Carga de pedidos</p>
        <h1 id="personal-titulo">Personal del sector</h1>
        <p v-if="sector?.nombre" class="personal__sector">{{ sector.nombre }}</p>
      </div>
      <div class="personal__acciones-cabecera">
        <button class="personal__boton" type="button" @click="agregarPersonal">Agregar personal</button>
        <RouterLink class="personal__volver" :to="{ name: 'jefe-pedidos' }">
          Volver a carga de pedidos
        </RouterLink>
      </div>
    </header>

    <form class="personal__busqueda" role="search" @submit.prevent="buscar">
      <label>
        <span>Nombre o apellido</span>
        <input v-model="filtros.q" type="search" autocomplete="off" placeholder="Ej.: María Pérez" />
      </label>
      <label>
        <span>DNI</span>
        <input v-model="filtros.dni" type="search" inputmode="numeric" autocomplete="off" placeholder="Ej.: 30123456" />
      </label>
      <div class="personal__acciones-busqueda">
        <button class="personal__boton" type="submit" :disabled="cargando">Buscar</button>
        <button
          v-if="filtros.q || filtros.dni"
          class="personal__limpiar"
          type="button"
          :disabled="cargando"
          @click="filtros.q = ''; filtros.dni = ''; buscar()"
        >
          Limpiar
        </button>
      </div>
    </form>

    <p v-if="mensajeGuardado" class="personal__exito" role="status">{{ mensajeGuardado }}</p>
    <ApiErrorNotice :error="errorCarga" :accion-reintentar="cargarPersonal" siempre-reintentar />

    <div v-if="cargando" class="personal__cargando">
      <LoadingSpinner etiqueta="Cargando personal…" />
    </div>

    <template v-else-if="!errorCarga">
      <p class="personal__cantidad" aria-live="polite">
        {{ resultado.total }} {{ resultado.total === 1 ? 'persona encontrada' : 'personas encontradas' }}
      </p>

      <EmptyState
        v-if="resultado.items.length === 0"
        titulo="No hay personal para mostrar"
        descripcion="Probá cambiar los criterios de búsqueda."
      />

      <template v-else>
        <div class="personal__tabla-contenedor">
          <table class="personal__tabla">
            <caption class="sr-only">Personal activo asignado al sector</caption>
            <thead>
              <tr>
                <th scope="col">DNI</th>
                <th scope="col">Apellido y nombre</th>
                <th scope="col">Tipo de menú</th>
                <th scope="col"><span class="sr-only">Acciones</span></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="persona in resultado.items" :key="persona.id">
                <td>{{ persona.dni }}</td>
                <td>{{ persona.apellido }}, {{ persona.nombre }}</td>
                <td>{{ persona.tipo_menu?.nombre ?? 'Sin asignar' }}</td>
                <td class="personal__acciones">
                  <button type="button" class="personal__editar" :disabled="eliminando" @click="editarPersonal(persona)">Editar</button>
                  <button type="button" class="personal__eliminar" :disabled="eliminando" @click="solicitarEliminacion(persona)">Eliminar</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <ul class="personal__tarjetas" aria-label="Personal del sector">
          <li v-for="persona in resultado.items" :key="persona.id" class="personal__tarjeta">
            <h2>{{ persona.apellido }}, {{ persona.nombre }}</h2>
            <dl>
              <div><dt>DNI</dt><dd>{{ persona.dni }}</dd></div>
              <div><dt>Tipo de menú</dt><dd>{{ persona.tipo_menu?.nombre ?? 'Sin asignar' }}</dd></div>
            </dl>
            <div class="personal__acciones-tarjeta">
              <button type="button" class="personal__editar" :disabled="eliminando" @click="editarPersonal(persona)">Editar ficha</button>
              <button type="button" class="personal__eliminar" :disabled="eliminando" @click="solicitarEliminacion(persona)">Eliminar ficha</button>
            </div>
          </li>
        </ul>

        <nav v-if="resultado.paginas > 1" class="personal__paginacion" aria-label="Páginas del listado">
          <button type="button" :disabled="paginaActual <= 1 || cargando" @click="cambiarPagina(paginaActual - 1)">
            Anterior
          </button>
          <span>Página {{ resultado.pagina }} de {{ resultado.paginas }}</span>
          <button type="button" :disabled="paginaActual >= resultado.paginas || cargando" @click="cambiarPagina(paginaActual + 1)">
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

<style scoped>
.personal { max-width: 76rem; margin: 0 auto; color: #0f172a; }
.personal__cabecera { display: flex; align-items: flex-end; justify-content: space-between; gap: 1rem; margin-bottom: 1.5rem; }
.personal__sobrelinea { margin: 0 0 .35rem; color: #1d4ed8; font-size: .78rem; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; }
h1 { margin: 0; font-size: clamp(1.6rem, 4vw, 2.1rem); letter-spacing: -.03em; }
.personal__sector { margin: .35rem 0 0; color: #64748b; }
.personal__volver { color: #1d4ed8; font-size: .9rem; font-weight: 600; text-decoration: none; }
.personal__volver:hover { text-decoration: underline; }
.personal__acciones-cabecera { display: flex; align-items: center; gap: .75rem; }
.personal__exito { margin: 0 0 1rem; border-radius: .5rem; background: #ecfdf5; padding: .75rem 1rem; color: #047857; }
.personal__busqueda { display: flex; flex-wrap: wrap; align-items: flex-end; gap: .85rem; margin-bottom: 1.25rem; border: 1px solid #e2e8f0; border-radius: .8rem; background: white; padding: 1rem; }
.personal__busqueda label { display: grid; flex: 1 1 13rem; gap: .35rem; color: #334155; font-size: .84rem; font-weight: 600; }
.personal__busqueda input { min-height: 2.75rem; width: 100%; border: 1px solid #cbd5e1; border-radius: .45rem; padding: .55rem .7rem; color: #0f172a; font: inherit; }
.personal__busqueda input:focus { outline: 3px solid #bfdbfe; border-color: #2563eb; }
.personal__acciones-busqueda { display: flex; gap: .6rem; }
.personal__boton, .personal__paginacion button { min-height: 2.75rem; border: 0; border-radius: .45rem; background: #1d4ed8; padding: .55rem .9rem; color: white; font: inherit; font-weight: 650; cursor: pointer; }
.personal__limpiar { border: 1px solid #cbd5e1; border-radius: .45rem; background: white; padding: .5rem .8rem; color: #334155; font: inherit; cursor: pointer; }
button:disabled { cursor: not-allowed; opacity: .55; }
.personal__cantidad { color: #64748b; font-size: .9rem; }
.personal__tabla-contenedor { overflow-x: auto; border: 1px solid #e2e8f0; border-radius: .75rem; background: white; }
.personal__tabla { width: 100%; border-collapse: collapse; text-align: left; }
.personal__tabla th, .personal__tabla td { padding: .85rem 1rem; border-bottom: 1px solid #e2e8f0; }
.personal__tabla th { background: #f8fafc; color: #475569; font-size: .78rem; text-transform: uppercase; letter-spacing: .04em; }
.personal__tabla tbody tr:last-child td { border-bottom: 0; }
.personal__acciones { text-align: right; white-space: nowrap; }
.personal__acciones .personal__editar { margin-right: .45rem; }
.personal__editar { min-height: 2.4rem; border: 1px solid #93c5fd; border-radius: .45rem; background: #eff6ff; padding: .4rem .7rem; color: #1d4ed8; font: inherit; font-size: .85rem; font-weight: 650; cursor: pointer; }
.personal__eliminar { min-height: 2.4rem; border: 1px solid #fecaca; border-radius: .45rem; background: #fff7f7; padding: .4rem .7rem; color: #b91c1c; font: inherit; font-size: .85rem; font-weight: 650; cursor: pointer; }
.personal__acciones-tarjeta { display: flex; gap: .55rem; margin-top: .85rem; }
.personal__tarjetas { display: none; margin: 0; padding: 0; list-style: none; }
.personal__cargando { display: flex; align-items: center; gap: .65rem; padding: 1rem 0; color: #475569; }
.personal__paginacion { display: flex; align-items: center; justify-content: center; gap: 1rem; margin-top: 1.25rem; }
.personal__paginacion span { color: #475569; font-size: .9rem; }
.personal__paginacion button { min-width: 6rem; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }

@media (max-width: 640px) {
  .personal__cabecera { align-items: flex-start; flex-direction: column; }
  .personal__acciones-cabecera { flex-wrap: wrap; }
  .personal__busqueda { align-items: stretch; }
  .personal__busqueda label { flex-basis: 100%; }
  .personal__acciones-busqueda { width: 100%; }
  .personal__boton, .personal__limpiar { flex: 1; }
  .personal__tabla-contenedor { display: none; }
  .personal__tarjetas { display: grid; gap: .75rem; }
  .personal__tarjeta { border: 1px solid #e2e8f0; border-radius: .75rem; background: white; padding: 1rem; }
  .personal__tarjeta h2 { margin: 0 0 .75rem; font-size: 1rem; }
  .personal__tarjeta dl { display: grid; gap: .45rem; margin: 0; }
  .personal__tarjeta dl div { display: flex; justify-content: space-between; gap: .75rem; font-size: .86rem; }
  .personal__tarjeta dt { color: #64748b; }
  .personal__tarjeta dd { margin: 0; text-align: right; }
  .personal__acciones-tarjeta button { flex: 1; }
  .personal__paginacion { gap: .5rem; }
  .personal__paginacion span { text-align: center; }
}
</style>
