<script setup>
/** Separa lo pedido de lo autorizado en dos bloques de solo lectura. */
import { AUTORIZACION_NINGUNA, AUTORIZACION_PENDIENTE } from '@/request/detail'

defineProps({
  resumen: { type: Object, required: true },
})

/** Compone una cantidad con la palabra que corresponde, sin textos ambiguos. */
function cantidad(valor, singular, plural) {
  const numero = Math.max(0, Number(valor) || 0)
  return `${numero} ${numero === 1 ? singular : plural}`
}

/** Capitaliza la primera letra del menú solo al mostrarlo. */
function nombreMenu(nombre) {
  const texto = String(nombre ?? '').trim()
  return texto ? texto.charAt(0).toLocaleUpperCase('es-AR') + texto.slice(1) : texto
}
</script>

<template>
  <section
    class="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    aria-labelledby="titulo-resumen-pedido"
  >
    <h2 id="titulo-resumen-pedido" class="m-0 text-lg font-bold text-slate-950">
      Resumen del pedido
    </h2>

    <div class="@container min-w-0">
      <div class="grid gap-4 @2xl:grid-cols-2">
        <section
          class="grid content-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4"
          aria-labelledby="titulo-resumen-solicitado"
        >
          <h3 id="titulo-resumen-solicitado" class="m-0 text-base font-bold text-slate-950">
            Pedido
          </h3>
          <dl class="m-0 grid gap-2">
            <div
              v-for="fila in resumen.pedidoPorComida"
              :key="fila.comida"
              class="grid gap-1 border-b border-slate-200 pb-2 last:border-0 last:pb-0"
            >
              <dt class="font-semibold text-slate-900">{{ fila.comida }}</dt>
              <dd class="m-0 flex flex-wrap gap-x-2 gap-y-1 text-sm text-slate-700">
                <span>{{ cantidad(fila.solicitadas, 'solicitada', 'solicitadas') }}</span>
                <span aria-hidden="true">·</span>
                <span class="font-medium text-emerald-800">
                  {{ cantidad(fila.regulares, 'regular', 'regulares') }}
                </span>
                <span aria-hidden="true">·</span>
                <span class="font-medium text-amber-900">
                  {{ cantidad(fila.excepciones, 'excepción', 'excepciones') }}
                </span>
              </dd>
            </div>
          </dl>
          <p class="m-0 border-t border-slate-200 pt-3 text-sm font-semibold text-slate-900">
            Total:
            {{ cantidad(resumen.totalPedido.solicitadas, 'solicitada', 'solicitadas') }} ·
            {{ cantidad(resumen.totalPedido.regulares, 'regular', 'regulares') }} ·
            {{ cantidad(resumen.totalPedido.excepciones, 'excepción', 'excepciones') }}
          </p>
        </section>

        <section
          class="grid content-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4"
          aria-labelledby="titulo-resumen-autorizado"
        >
          <h3 id="titulo-resumen-autorizado" class="m-0 text-base font-bold text-slate-950">
            Autorizado (solo lectura)
          </h3>

          <p
            v-if="resumen.modoAutorizacion === AUTORIZACION_PENDIENTE"
            class="m-0 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-sm font-medium text-blue-900"
          >
            Pendiente de revisión por el Servicio de Alimentación
          </p>
          <p
            v-else-if="resumen.modoAutorizacion === AUTORIZACION_NINGUNA"
            class="m-0 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-800"
          >
            Ninguna comida fue autorizada
          </p>
          <template v-else>
            <dl class="m-0 grid gap-2">
              <div
                v-for="fila in resumen.autorizadoPorComida"
                :key="fila.comida"
                class="grid gap-1 border-b border-slate-200 pb-2 last:border-0 last:pb-0"
              >
                <dt class="font-semibold text-slate-900">{{ fila.comida }}</dt>
                <dd class="m-0 flex flex-wrap gap-x-2 gap-y-1 text-sm text-slate-700">
                  <span class="font-medium text-blue-800">
                    {{ cantidad(fila.autorizadas, 'autorizada', 'autorizadas') }}
                  </span>
                  <span aria-hidden="true">·</span>
                  <span class="font-medium text-slate-700">
                    {{ cantidad(fila.no_autorizadas, 'no autorizada', 'no autorizadas') }}
                  </span>
                </dd>
              </div>
            </dl>
            <p class="m-0 border-t border-slate-200 pt-3 text-sm font-semibold text-slate-900">
              Total:
              {{ cantidad(resumen.totalAutorizado.autorizadas, 'autorizada', 'autorizadas') }} ·
              {{ cantidad(resumen.totalAutorizado.no_autorizadas, 'no autorizada', 'no autorizadas') }}
            </p>
          </template>
        </section>
      </div>
    </div>

    <p
      v-if="resumen.porMenu.length"
      class="m-0 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-slate-700"
      aria-label="Desglose de lo pedido por tipo de menú"
    >
      <span
        v-for="(menu, indice) in resumen.porMenu"
        :key="menu.tipo_menu"
        class="inline-flex items-center gap-x-2"
      >
        <span v-if="indice" aria-hidden="true">·</span>
        <span>
          {{ nombreMenu(menu.tipo_menu) }}
          <span class="font-semibold text-slate-900">{{ menu.solicitadas }}</span>
        </span>
      </span>
    </p>
  </section>
</template>
