<script setup>
/** Presenta la identidad de la sesión y sus acciones principales. */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { http } from '@/services/httpClient'
import { getUsuario, limpiarSesion } from '@/services/tokenStorage'

defineProps({
  menuAbierto: { type: Boolean, default: false },
})
defineEmits(['toggle-menu'])

const router = useRouter()
const menuUsuarioRef = ref(null)
const usuario = ref(getUsuario())
const menuUsuarioAbierto = ref(false)
const cerrandoSesion = ref(false)

/** Capitaliza cada palabra y corrige tildes visibles conocidas del portal. */
function capitalizar(texto) {
  if (!texto) return ''
  return String(texto)
    .trim()
    .toLocaleLowerCase('es-AR')
    .replace(/(^|[\s'-])([\p{L}])/gu, (_coincidencia, separador, letra) =>
      `${separador}${letra.toLocaleUpperCase('es-AR')}`,
    )
    .replace(/\bMartin\b/g, 'Martín')
    .replace(/\bQuirofano\b/g, 'Quirófano')
    .replace(/\bAlimentacion\b/g, 'Alimentación')
}

const nombreCompleto = computed(() =>
  capitalizar([usuario.value?.nombre, usuario.value?.apellido].filter(Boolean).join(' ')),
)
const rol = computed(() => capitalizar(usuario.value?.rol?.nombre))
const sector = computed(() => capitalizar(usuario.value?.sector?.nombre))
const iniciales = computed(() => {
  const partes = nombreCompleto.value.split(/\s+/).filter(Boolean)
  return partes.length > 1
    ? `${partes[0][0]}${partes.at(-1)[0]}`.toLocaleUpperCase('es-AR')
    : partes[0]?.slice(0, 2).toLocaleUpperCase('es-AR') ?? 'U'
})

/** Alterna el menú de datos del usuario. */
function alternarMenuUsuario() {
  menuUsuarioAbierto.value = !menuUsuarioAbierto.value
}

/** Cierra el menú de usuario cuando se hace clic fuera de él. */
function cerrarMenuExterno(evento) {
  if (!menuUsuarioRef.value?.contains(evento.target)) {
    menuUsuarioAbierto.value = false
  }
}

/** Cierra el menú de usuario al presionar Escape. */
function cerrarMenuConEscape(evento) {
  if (evento.key === 'Escape') menuUsuarioAbierto.value = false
}

onMounted(() => {
  document.addEventListener('click', cerrarMenuExterno)
  document.addEventListener('keydown', cerrarMenuConEscape)
})

onUnmounted(() => {
  document.removeEventListener('click', cerrarMenuExterno)
  document.removeEventListener('keydown', cerrarMenuConEscape)
})

/** Cierra la sesión remota y elimina siempre las credenciales locales. */
async function cerrarSesion() {
  if (cerrandoSesion.value) return
  cerrandoSesion.value = true
  try {
    await http.post('auth/logout')
  } catch {
    // La sesión local se elimina aunque el servidor no responda.
  } finally {
    limpiarSesion()
    usuario.value = null
    await router.replace({ name: 'login' })
    cerrandoSesion.value = false
  }
}
</script>

<template>
  <header class="app-header">
    <button
      class="app-header__toggle"
      type="button"
      :aria-label="menuAbierto ? 'Ocultar menú de navegación' : 'Mostrar menú de navegación'"
      aria-controls="menu-principal"
      :aria-expanded="menuAbierto"
      @click="$emit('toggle-menu')"
    >
      <span aria-hidden="true">☰</span>
    </button>

    <RouterLink
      class="app-header__marca"
      :to="{ name: usuario?.rol?.nombre === 'Sector Comedor' ? 'entrega' : 'home' }"
    >
      <svg class="app-header__isotipo" viewBox="0 0 40 40" role="img" aria-label="Emblema de salud">
        <path d="M20 2.5 35 8v11.1c0 8.1-5.6 14.6-15 18.4C10.6 33.7 5 27.2 5 19.1V8l15-5.5Z" />
        <path class="app-header__cruz" d="M17 10h6v7h7v6h-7v7h-6v-7h-7v-6h7z" />
      </svg>
      <span class="app-header__marca-texto">
        <strong>Hospital</strong>
        <span>Sor María Ludovica</span>
      </span>
    </RouterLink>

    <div class="app-header__usuario" ref="menuUsuarioRef">
      <div class="app-header__datos">
        <span class="app-header__nombre" :title="nombreCompleto">{{ nombreCompleto }}</span>
        <span class="app-header__rol" :title="sector ? `${rol} · ${sector}` : rol">
          {{ rol }}<template v-if="sector"> · {{ sector }}</template>
        </span>
      </div>

      <button
        class="app-header__cuenta"
        type="button"
        aria-label="Abrir menú de usuario"
        aria-controls="menu-usuario"
        :aria-expanded="menuUsuarioAbierto"
        @click="alternarMenuUsuario"
      >
        <span class="app-header__iniciales" aria-hidden="true">{{ iniciales }}</span>
        <span class="app-header__lineas" aria-hidden="true"><i></i><i></i><i></i></span>
      </button>

      <section
        v-if="menuUsuarioAbierto"
        id="menu-usuario"
        class="app-header__desplegable"
        aria-label="Datos de la cuenta"
      >
        <p class="app-header__titulo-desplegable">Mi perfil</p>
        <div class="app-header__resumen">
          <span class="app-header__iniciales app-header__iniciales--grandes" aria-hidden="true">
            {{ iniciales }}
          </span>
          <div class="app-header__identidad">
            <strong :title="nombreCompleto">{{ nombreCompleto }}</strong>
            <span>{{ rol }}</span>
          </div>
        </div>
        <div class="app-header__sector">
          <span>Sector</span>
          <strong>{{ sector || 'Sin sector asignado' }}</strong>
        </div>
        <button
          class="app-header__salir"
          type="button"
          :disabled="cerrandoSesion"
          @click="cerrarSesion"
        >
          {{ cerrandoSesion ? 'Cerrando sesión…' : 'Cerrar sesión' }}
        </button>
      </section>
    </div>
  </header>
</template>

<style scoped>
.app-header {
  position: relative;
  z-index: 40;
  display: flex;
  min-height: 4.5rem;
  align-items: center;
  gap: 0.85rem;
  border-bottom: 1px solid #e2e8f0;
  background: #fff;
  box-shadow: 0 2px 4px rgb(0 0 0 / 5%);
  padding: 0.5rem 1.25rem;
}

.app-header__toggle {
  display: inline-flex;
  width: 2.75rem;
  height: 2.75rem;
  align-items: center;
  justify-content: center;
  border: 1px solid #dbe3ee;
  border-radius: 0.65rem;
  background: #fff;
  color: #0f172a;
  font-size: 1.25rem;
  cursor: pointer;
}

.app-header__marca {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 0.65rem;
  color: #0f172a;
  text-decoration: none;
}

.app-header__isotipo {
  width: 2.45rem;
  height: 2.45rem;
  flex: 0 0 auto;
  fill: #1e40af;
}

.app-header__cruz {
  fill: #fff;
}

.app-header__marca-texto {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
  white-space: nowrap;
}

.app-header__marca-texto strong {
  font-size: 0.95rem;
  font-weight: 750;
}

.app-header__marca-texto span {
  color: #475569;
  font-size: 0.76rem;
}

.app-header__usuario {
  position: relative;
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 0.8rem;
  margin-left: auto;
}

.app-header__datos {
  display: flex;
  min-width: 5rem;
  max-width: clamp(10rem, 25vw, 22rem);
  flex-direction: column;
  text-align: right;
  line-height: 1.35;
}

.app-header__nombre,
.app-header__rol {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.app-header__nombre {
  color: #0f172a;
  font-size: 0.92rem;
  font-weight: 700;
}

.app-header__rol {
  color: #64748b;
  font-size: 0.78rem;
}

.app-header__cuenta {
  display: inline-flex;
  min-height: 2.8rem;
  align-items: center;
  gap: 0.55rem;
  border: 1px solid #dbe3ee;
  border-radius: 0.8rem;
  background: #fff;
  padding: 0.3rem 0.55rem;
  cursor: pointer;
}

.app-header__cuenta:hover,
.app-header__toggle:hover {
  background: #f8fafc;
}

.app-header__iniciales {
  display: grid;
  width: 2rem;
  height: 2rem;
  place-items: center;
  border-radius: 50%;
  background: #dbeafe;
  color: #1e40af;
  font-size: 0.78rem;
  font-weight: 800;
}

.app-header__lineas {
  display: grid;
  width: 1rem;
  gap: 3px;
}

.app-header__lineas i {
  display: block;
  height: 2px;
  border-radius: 2px;
  background: #334155;
}

.app-header__desplegable {
  position: absolute;
  z-index: 50;
  top: calc(100% + 0.6rem);
  right: 0;
  width: min(20rem, calc(100vw - 1.5rem));
  overflow: hidden;
  border: 1px solid #e2e8f0;
  border-radius: 0.9rem;
  background: #fff;
  box-shadow: 0 16px 35px rgb(15 23 42 / 16%);
}

.app-header__resumen {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 1rem;
}

.app-header__titulo-desplegable {
  margin: 0;
  border-bottom: 1px solid #e2e8f0;
  padding: 0.75rem 1rem 0;
  color: #64748b;
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.app-header__iniciales--grandes {
  width: 2.75rem;
  height: 2.75rem;
  font-size: 0.9rem;
}

.app-header__identidad {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 0.2rem;
}

.app-header__identidad strong,
.app-header__identidad span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.app-header__identidad strong {
  color: #0f172a;
  font-size: 0.9rem;
}

.app-header__identidad span,
.app-header__sector span {
  color: #64748b;
  font-size: 0.8rem;
}

.app-header__sector {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  border-top: 1px solid #e2e8f0;
  padding: 0.75rem 1rem;
}

.app-header__sector strong {
  color: #334155;
  font-size: 0.86rem;
}

.app-header__salir {
  width: 100%;
  min-height: 2.8rem;
  border: 0;
  border-top: 1px solid #fee2e2;
  background: #fff;
  padding: 0.7rem 1rem;
  color: #b91c1c;
  font: inherit;
  font-size: 0.88rem;
  font-weight: 700;
  text-align: left;
  cursor: pointer;
}

.app-header__salir:hover {
  background: #fef2f2;
}

.app-header__salir:disabled {
  cursor: wait;
  opacity: 0.65;
}

button:focus-visible,
.app-header__marca:focus-visible {
  outline: 3px solid #93c5fd;
  outline-offset: 2px;
}

@media (max-width: 520px) {
  .app-header {
    gap: 0.55rem;
    padding-inline: 0.65rem;
  }

  .app-header__datos {
    max-width: 7.5rem;
  }

  .app-header__marca-texto span {
    display: none;
  }

  .app-header__marca-texto strong {
    max-width: 5.8rem;
    overflow: hidden;
    font-size: 0.82rem;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .app-header__usuario {
    gap: 0.4rem;
  }
}

@media (min-width: 767px) {
  .app-header__toggle {
    display: none;
  }
}
</style>
