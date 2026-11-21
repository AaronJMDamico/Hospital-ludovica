<script setup>
/** Construye la navegación lateral a partir de las rutas autorizadas. */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { eventoSesionCambiada, getUsuario } from '@/services/tokenStorage'

const router = useRouter()
const route = useRoute()
const usuario = ref(getUsuario())
const rol = computed(() => usuario.value?.rol?.nombre)
const sector = computed(() => usuario.value?.sector?.nombre)
const opciones = computed(() =>
  router
    .getRoutes()
    .filter((ruta) => ruta.meta.menu && ruta.meta.roles?.includes(rol.value))
    .sort((a, b) => (a.meta.menu.orden ?? 0) - (b.meta.menu.orden ?? 0)),
)

/** Indica si una opción representa la ruta activa o una de sus subrutas. */
function estaActiva(ruta) {
  return route.matched.some((registro) => registro.name === ruta.name)
}

/** Actualiza los enlaces visibles cuando cambia el usuario autenticado. */
function actualizarUsuario() {
  usuario.value = getUsuario()
}

onMounted(() => window.addEventListener(eventoSesionCambiada, actualizarUsuario))
onUnmounted(() => window.removeEventListener(eventoSesionCambiada, actualizarUsuario))
</script>

<template>
  <nav class="nav-menu" aria-label="Navegación principal">
    <div>
      <p class="nav-menu__titulo">Menú</p>
      <ul class="nav-menu__lista">
        <li v-for="opcion in opciones" :key="opcion.name">
          <RouterLink
            class="nav-menu__enlace"
            :class="{ 'nav-menu__enlace--activo': estaActiva(opcion) }"
            :to="{ name: opcion.name }"
            :aria-current="estaActiva(opcion) ? 'page' : undefined"
          >
            {{ opcion.meta.menu.label }}
          </RouterLink>
        </li>
      </ul>
    </div>

    <footer class="nav-menu__pie">
      <span class="nav-menu__indicador" aria-hidden="true"></span>
      <div>
        <span class="nav-menu__pie-etiqueta">{{ sector ? 'Sector asignado' : 'Portal operativo' }}</span>
        <strong>{{ sector || 'Hospital Sor María Ludovica' }}</strong>
      </div>
    </footer>
  </nav>
</template>

<style scoped>
.nav-menu {
  display: flex;
  min-height: 100%;
  flex-direction: column;
  justify-content: space-between;
  padding: 1.25rem 0.875rem;
}

.nav-menu__titulo {
  margin: 0 0 0.75rem 0.65rem;
  color: #6b7280;
  font-size: 0.875rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.nav-menu__lista {
  display: grid;
  gap: 0.25rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.nav-menu__enlace {
  position: relative;
  display: flex;
  min-height: 2.75rem;
  align-items: center;
  border-radius: 0.4rem;
  padding: 0.5rem 0.75rem 0.5rem 1rem;
  color: #374151;
  cursor: pointer;
  font-weight: 500;
  text-decoration: none;
}

.nav-menu__enlace:hover {
  background: #f3f4f6;
}

.nav-menu__enlace--activo {
  background: #eff6ff;
  color: #1d4ed8;
  font-weight: 700;
}

.nav-menu__enlace--activo::before {
  position: absolute;
  inset: 0 auto 0 0;
  width: 4px;
  border-radius: 0 4px 4px 0;
  background: #1e40af;
  content: '';
}

.nav-menu__pie {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  margin-top: 2rem;
  border-top: 1px solid #e2e8f0;
  padding: 1rem 0.4rem 0.25rem;
}

.nav-menu__indicador {
  width: 0.55rem;
  height: 0.55rem;
  flex: 0 0 auto;
  margin-top: 0.27rem;
  border-radius: 50%;
  background: #1e40af;
}

.nav-menu__pie div {
  display: grid;
  min-width: 0;
  gap: 0.2rem;
}

.nav-menu__pie-etiqueta {
  color: #64748b;
  font-size: 0.875rem;
}

.nav-menu__pie strong {
  overflow: hidden;
  color: #334155;
  font-size: 0.875rem;
  text-overflow: ellipsis;
}

.nav-menu__enlace:focus-visible {
  outline: 3px solid #93c5fd;
  outline-offset: 2px;
}
</style>
