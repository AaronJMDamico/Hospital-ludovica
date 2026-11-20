<script setup>
/** Organiza la barra superior, el sidebar adaptable y el contenido de la ruta. */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import AppHeader from '@/components/layout/AppHeader.vue'
import NavMenu from '@/components/layout/NavMenu.vue'

const route = useRoute()
const menuAbierto = ref(false)
const sidebarColapsado = ref(false)
const esEscritorio = ref(false)
const navegacionAbierta = computed(() =>
  esEscritorio.value ? !sidebarColapsado.value : menuAbierto.value,
)

/** Actualiza el comportamiento del control según el ancho de la ventana. */
function actualizarModoNavegacion() {
  esEscritorio.value = window.matchMedia('(min-width: 767px)').matches
}

/** Abre el drawer en móvil o colapsa el sidebar en pantallas amplias. */
function alternarNavegacion() {
  if (esEscritorio.value) {
    sidebarColapsado.value = !sidebarColapsado.value
    return
  }
  menuAbierto.value = !menuAbierto.value
}

onMounted(() => {
  actualizarModoNavegacion()
  window.addEventListener('resize', actualizarModoNavegacion)
})

onUnmounted(() => {
  window.removeEventListener('resize', actualizarModoNavegacion)
})

/** Cierra el menú móvil después de cambiar de sección. */
watch(
  () => route.fullPath,
  () => {
    menuAbierto.value = false
  },
)
</script>

<template>
  <div class="app-layout">
    <AppHeader :menu-abierto="navegacionAbierta" @toggle-menu="alternarNavegacion" />

    <div class="app-layout__cuerpo">
      <button
        v-if="menuAbierto"
        class="app-layout__fondo"
        type="button"
        aria-label="Cerrar menú"
        @click="menuAbierto = false"
      />

      <aside
        id="menu-principal"
        class="app-layout__lateral"
        :class="{
          'app-layout__lateral--abierto': menuAbierto,
          'app-layout__lateral--colapsado': esEscritorio && sidebarColapsado,
        }"
        :aria-hidden="!navegacionAbierta"
      >
        <NavMenu />
      </aside>

      <main id="contenido-principal" class="app-layout__contenido">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.app-layout {
  min-height: 100dvh;
  color: #1f2937;
  background: #f1f5f9;
}

.app-layout__cuerpo {
  display: flex;
  min-height: calc(100dvh - 4.5rem);
}

.app-layout__lateral {
  position: fixed;
  z-index: 30;
  inset: 4.5rem auto 0 0;
  width: 17rem;
  overflow-y: auto;
  border-right: 1px solid #e5e7eb;
  background: white;
  transform: translateX(-100%);
  transition: transform 180ms ease;
}

.app-layout__lateral--abierto {
  transform: translateX(0);
}

.app-layout__lateral--colapsado {
  width: 0;
  flex-basis: 0;
  overflow: hidden;
  border-right: 0;
  transform: none;
}

.app-layout__fondo {
  position: fixed;
  z-index: 20;
  inset: 4.5rem 0 0;
  border: 0;
  background: rgb(15 23 42 / 45%);
}

.app-layout__contenido {
  width: 100%;
  min-width: 0;
  padding: 1.5rem;
}

@media (min-width: 767px) {
  .app-layout__lateral {
    position: static;
    flex: 0 0 17rem;
    transform: none;
  }

  .app-layout__lateral--colapsado {
    flex-basis: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .app-layout__lateral {
    transition: none;
  }
}
</style>
