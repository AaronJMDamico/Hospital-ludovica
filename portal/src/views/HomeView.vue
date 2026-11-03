<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import BaseCard from '@/components/card/BaseCard.vue'
import { ROLES_PORTAL } from '@/services/auth'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const authStore = useAuthStore()

const PANTALLAS_POR_ROL = {
  [ROLES_PORTAL.JEFE_SERVICIO]: {
    titulo: 'Carga de pedidos del sector',
    descripcion: 'Registrá y consultá las solicitudes diarias de viandas para el personal de tu sector.',
  },
  [ROLES_PORTAL.SERVICIO_ALIMENTACION]: {
    titulo: 'Pedidos pendientes de autorización del día',
    descripcion: 'Revisá, ajustá y autorizá o rechazá las solicitudes enviadas por los sectores.',
  },
  [ROLES_PORTAL.SECTOR_COMEDOR]: {
    titulo: 'Búsqueda de comensales · Modo Kiosco',
    descripcion: 'Buscá personal por DNI, nombre o apellido para verificar y registrar la entrega de comidas.',
  },
}

const infoPantalla = computed(() => {
  return (
    PANTALLAS_POR_ROL[authStore.rol] ?? {
      titulo: route.meta?.titulo ?? 'Panel principal',
      descripcion: 'Seleccioná una operación para continuar.',
    }
  )
})
</script>

<template>
  <main class="max-w-5xl mx-auto px-4 py-8">
    <BaseCard max-width-class="max-w-full">
      <div class="space-y-2">
        <p class="text-xs font-semibold uppercase tracking-wider text-blue-700">
          {{ authStore.rol }}
          <span v-if="authStore.usuario?.sector">
            · Sector {{ authStore.usuario.sector.nombre }}
          </span>
        </p>
        <h1 class="text-2xl font-bold text-gray-900">
          {{ infoPantalla.titulo }}
        </h1>
        <p class="text-sm text-gray-600">
          {{ infoPantalla.descripcion }}
        </p>
      </div>
    </BaseCard>
  </main>
</template>
