<script setup>
import { computed, ref } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import BaseButton from '@/components/buttons/BaseButton.vue'
import BaseAlert from '@/components/alert/BaseAlert.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cerrandoSesion = ref(false)

const mostrarBarra = computed(() => authStore.estaAutenticado && !route.meta?.public)

/**
 * Ejecuta el cierre de sesión contra POST /api/auth/logout, limpia el estado local
 * y redirige a la pantalla de inicio de sesión.
 *
 * @returns {Promise<void>}
 */
async function manejarLogout() {
  cerrandoSesion.value = true
  try {
    await authStore.cerrarSesion()
    await router.replace({ name: 'login' })
  } finally {
    cerrandoSesion.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-gray-50 text-gray-900">
    <header
      v-if="mostrarBarra"
      class="bg-white border-b border-gray-200 px-4 py-3 shadow-xs">
      <div class="max-w-5xl mx-auto flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-center gap-3">
          <span
            class="flex size-9 items-center justify-center rounded-lg bg-blue-700 text-xs font-bold text-white"
            aria-hidden="true">
            GH
          </span>
          <div>
            <p class="text-sm font-semibold text-gray-900 leading-tight">
              Servicio de Alimentación y Dietética
            </p>
            <p class="text-xs text-gray-500">
              Hospital "Sor María Ludovica"
            </p>
          </div>
        </div>

        <div class="flex items-center gap-4">
          <div class="text-right">
            <p class="text-sm font-medium text-gray-900 leading-tight">
              {{ authStore.nombreCompleto }}
            </p>
            <p class="text-xs text-gray-500">
              {{ authStore.rol }}
            </p>
          </div>

          <BaseButton
            variant="secondary"
            :loading="cerrandoSesion"
            loading-text="Saliendo…"
            @click="manejarLogout">
            Cerrar sesión
          </BaseButton>
        </div>
      </div>
    </header>
    <div v-if="mostrarBarra && authStore.aviso" class="max-w-5xl mx-auto px-4 pt-4">
      <BaseAlert :variant="authStore.aviso.tipo">
        {{ authStore.aviso.texto }}
      </BaseAlert>
    </div>
    <RouterView />
  </div>
</template>
