<script setup>
/** Lista las solicitudes de una comida como tabla en contenedores anchos y tarjetas en angostos. */
import RequestAuthorizationBadge from './RequestAuthorizationBadge.vue'
import RequestConditionBadge from './RequestConditionBadge.vue'

defineProps({
  solicitudes: { type: Array, required: true },
  mostrarAutorizacion: { type: Boolean, default: false },
})

/** Arma el nombre visible de la persona sin alterar el dato guardado. */
function nombrePersona(persona) {
  const apellido = String(persona?.apellido ?? '').trim()
  const nombre = String(persona?.nombre ?? '').trim()
  if (!apellido && !nombre) return 'Persona sin nombre'
  return `${apellido}, ${nombre}`.replace(/^,\s*/, '')
}

/** Capitaliza la primera letra del menú solo al mostrarlo. */
function nombreMenu(tipoMenu) {
  const nombre = String(tipoMenu?.nombre ?? '').trim()
  if (!nombre) return 'Sin tipo de menú'
  return nombre.charAt(0).toLocaleUpperCase('es-AR') + nombre.slice(1)
}

/** Devuelve una clave estable para cada fila aunque la API omita el id. */
function claveSolicitud(solicitud, indice) {
  return solicitud?.id ?? `${solicitud?.persona?.id ?? 'persona'}-${indice}`
}
</script>

<template>
  <div class="@container min-w-0">
    <div class="hidden overflow-hidden rounded-xl border border-slate-200 @4xl:block">
      <table class="w-full table-fixed border-collapse text-left text-sm">
        <colgroup>
          <col :class="mostrarAutorizacion ? 'w-[36%]' : 'w-[42%]'" />
          <col :class="mostrarAutorizacion ? 'w-[20%]' : 'w-[28%]'" />
          <col :class="mostrarAutorizacion ? 'w-[22%]' : 'w-[30%]'" />
          <col v-if="mostrarAutorizacion" class="w-[22%]" />
        </colgroup>
        <thead class="bg-slate-50 text-sm font-semibold text-slate-700">
          <tr>
            <th scope="col" class="px-3 py-3">Persona</th>
            <th scope="col" class="px-3 py-3">Menú</th>
            <th scope="col" class="px-3 py-3">Condición</th>
            <th v-if="mostrarAutorizacion" scope="col" class="px-3 py-3">Autorización</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-200">
          <tr
            v-for="(solicitud, indice) in solicitudes"
            :key="claveSolicitud(solicitud, indice)"
            class="align-top hover:bg-slate-50"
          >
            <td class="min-w-0 break-words px-3 py-3">
              <p class="m-0 font-semibold text-slate-950">
                {{ nombrePersona(solicitud.persona) }}
              </p>
              <p class="m-0 mt-0.5 text-sm text-slate-700">DNI {{ solicitud.persona?.dni || '—' }}</p>
              <p
                v-if="solicitud.persona?.activo === false"
                class="m-0 mt-1 text-sm font-medium text-amber-900"
              >
                Persona inactiva
              </p>
            </td>
            <td class="min-w-0 break-words px-3 py-3 text-slate-900">
              {{ nombreMenu(solicitud.tipo_menu) }}
            </td>
            <td class="px-3 py-3">
              <RequestConditionBadge :condicion="solicitud.condicion" />
            </td>
            <td v-if="mostrarAutorizacion" class="px-3 py-3">
              <RequestAuthorizationBadge :autorizada="solicitud.autorizada" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <ul class="m-0 grid list-none gap-3 p-0 @4xl:hidden">
      <li
        v-for="(solicitud, indice) in solicitudes"
        :key="claveSolicitud(solicitud, indice)"
        class="grid min-w-0 gap-3 rounded-xl border border-slate-200 p-3"
      >
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div class="min-w-0">
            <p class="m-0 break-words font-semibold text-slate-950">
              {{ nombrePersona(solicitud.persona) }}
            </p>
            <p class="m-0 mt-0.5 text-sm text-slate-700">DNI {{ solicitud.persona?.dni || '—' }}</p>
            <p
              v-if="solicitud.persona?.activo === false"
              class="m-0 mt-1 text-sm font-medium text-amber-900"
            >
              Persona inactiva
            </p>
          </div>
          <RequestConditionBadge :condicion="solicitud.condicion" />
        </div>
        <div class="flex flex-wrap items-center justify-between gap-2 text-sm">
          <span class="text-slate-700">
            Menú:
            <span class="font-medium text-slate-900">{{ nombreMenu(solicitud.tipo_menu) }}</span>
          </span>
          <span v-if="mostrarAutorizacion" class="flex flex-wrap items-center gap-2">
            <span class="text-slate-700">Autorización:</span>
            <RequestAuthorizationBadge :autorizada="solicitud.autorizada" />
          </span>
        </div>
      </li>
    </ul>
  </div>
</template>
