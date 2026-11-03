<script setup>
/** Muestra el resumen disponible para el rol y el sector de la sesión. */
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { http } from '@/services/httpClient'
import { ROLES_PORTAL } from '@/services/auth'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const authStore = useAuthStore()
const usuario = computed(() => authStore.usuario)
const comidas = ['Desayuno', 'Almuerzo', 'Merienda', 'Cena']
const cargando = ref(false)
const errorCarga = ref('')
const estadoPedido = ref('Pendiente')
const cupos = ref([])
const esJefe = computed(() => authStore.rol === ROLES_PORTAL.JEFE_SERVICIO)
const esEntrega = computed(() => route.name === 'entrega')
const infoPorRol = {
  [ROLES_PORTAL.JEFE_SERVICIO]:
    'Registrá y consultá las solicitudes diarias de viandas para el personal de tu sector.',
  [ROLES_PORTAL.SERVICIO_ALIMENTACION]:
    'Revisá, ajustá y autorizá o rechazá las solicitudes enviadas por los sectores.',
  [ROLES_PORTAL.SECTOR_COMEDOR]:
    'Buscá personal por DNI, nombre o apellido para verificar y registrar la entrega de comidas.',
}
const titulo = computed(
  () => route.meta?.titulo ?? (esEntrega.value ? 'Punto de entrega' : 'Inicio'),
)
const descripcion = computed(
  () => infoPorRol[authStore.rol] ?? 'Seleccioná una operación para continuar.',
)
const fechaHoy = new Date()
const fechaApi = [
  fechaHoy.getFullYear(),
  String(fechaHoy.getMonth() + 1).padStart(2, '0'),
  String(fechaHoy.getDate()).padStart(2, '0'),
].join('-')
const fechaLegible = new Intl.DateTimeFormat('es-AR', {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
}).format(fechaHoy)

/** Consulta los pedidos y cupos que la API limita al sector del Jefe autenticado. */
async function cargarResumen() {
  if (!esJefe.value) return
  cargando.value = true
  errorCarga.value = ''
  try {
    const [respuestaPedidos, respuestaCupos] = await Promise.all([
      http.get('requests', { fecha_inicio: fechaApi, fecha_fin: fechaApi }),
      http.get('quotas'),
    ])
    const pedido = respuestaPedidos.items?.find((item) => item.fecha_pedido === fechaApi)
    estadoPedido.value = pedido?.estado ?? 'Pendiente'
    const solicitadasRegulares = new Map(
      (pedido?.totales?.por_tipo_comida ?? []).map((item) => [
        item.tipo_comida,
        item.regulares ?? 0,
      ]),
    )
    cupos.value = comidas.map((comida) => {
      const cupo = respuestaCupos.items?.find((item) => item.comida === comida)
      const cantidad = cupo?.cantidad ?? 0
      const usadas = solicitadasRegulares.get(comida) ?? 0
      return {
        comida,
        cantidad,
        usadas,
        disponibles: Math.max(cantidad - usadas, 0),
        porcentaje: cantidad > 0 ? Math.min((usadas / cantidad) * 100, 100) : 0,
        configurado: Boolean(cupo),
      }
    })
  } catch (error) {
    errorCarga.value = error.mensaje ?? 'No se pudo cargar el resumen del sector.'
  } finally {
    cargando.value = false
  }
}

onMounted(cargarResumen)
</script>

<template>
  <section class="inicio" :aria-labelledby="'titulo-' + route.name">
    <header class="inicio__cabecera">
      <div>
        <span class="inicio__badge">Portal operativo</span>
        <h1 :id="'titulo-' + route.name">{{ titulo }}</h1>
        <p class="inicio__descripcion">
          {{ authStore.rol }}<span v-if="usuario?.sector?.nombre"> · Sector {{ usuario.sector.nombre }}</span>
        </p>
        <p class="inicio__descripcion">{{ descripcion }}</p>
        <p class="inicio__fecha">{{ fechaLegible }}</p>
      </div>
    </header>

    <template v-if="esJefe">
      <p v-if="errorCarga" class="inicio__error" role="alert">
        {{ errorCarga }}
        <button type="button" :disabled="cargando" @click="cargarResumen">
          {{ cargando ? 'Actualizando…' : 'Reintentar' }}
        </button>
      </p>

      <div class="inicio__tarjetas">
        <article class="tarjeta tarjeta--pedido">
          <div class="tarjeta__encabezado">
            <div>
              <p class="tarjeta__eyebrow">Estado del pedido</p>
              <h2>Pedido de hoy</h2>
            </div>
            <span class="tarjeta__icono tarjeta__icono--azul" aria-hidden="true">01</span>
          </div>
          <p v-if="cargando" class="tarjeta__valor">Consultando…</p>
          <p v-else class="tarjeta__estado" :class="`tarjeta__estado--${estadoPedido.toLowerCase()}`">
            <span class="tarjeta__punto" aria-hidden="true"></span>{{ estadoPedido }}
          </p>
          <p class="tarjeta__ayuda">{{ estadoPedido === 'Pendiente' ? 'Todavía no hay un pedido para hoy.' : 'Estado informado por el sistema.' }}</p>
        </article>

        <article class="tarjeta tarjeta--cupos">
          <div class="tarjeta__encabezado">
            <div>
              <p class="tarjeta__eyebrow">Disponibilidad del sector</p>
              <h2>Cupos de hoy</h2>
            </div>
            <span class="tarjeta__icono tarjeta__icono--verde" aria-hidden="true">04</span>
          </div>

          <p v-if="cargando" class="tarjeta__valor">Consultando cupos…</p>
          <p v-else-if="cupos.every((cupo) => !cupo.configurado)" class="tarjeta__ayuda">
            No hay cupos configurados para este sector.
          </p>
          <ul v-else class="cupos">
            <li v-for="cupo in cupos" :key="cupo.comida" class="cupos__fila">
              <div class="cupos__etiquetas">
                <span>{{ cupo.comida }}</span>
                <strong v-if="cupo.configurado">{{ cupo.disponibles }} disponibles <span>/ {{ cupo.cantidad }}</span></strong>
                <strong v-else class="cupos__sin-cupo">Sin cupo</strong>
              </div>
              <div class="cupos__barra" :aria-label="cupo.configurado ? `${cupo.disponibles} de ${cupo.cantidad} disponibles` : 'Sin cupo configurado'">
                <span :style="{ width: `${cupo.porcentaje}%` }"></span>
              </div>
            </li>
          </ul>
        </article>

        <article class="tarjeta tarjeta--atajo">
          <p class="tarjeta__eyebrow">Tu sector</p>
          <h2>Organizá los pedidos de comida</h2>
          <p class="tarjeta__ayuda">
            El resumen muestra el estado del pedido y los cupos disponibles para cada comida.
          </p>
          <span class="atajo__nota">{{ usuario?.sector?.nombre ?? 'Sector asignado' }}</span>
        </article>
      </div>
    </template>

    <article v-else class="inicio__tarjeta-simple">
      <p>{{ descripcion }}</p>
    </article>
  </section>
</template>

<style scoped>
.inicio {
  max-width: 76rem;
  margin: 0 auto;
  color: #0f172a;
}

.inicio__cabecera {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  margin: 0 0 1.5rem;
}

.inicio__badge {
  display: inline-flex;
  min-height: 1.6rem;
  align-items: center;
  border-radius: 999px;
  background: #dbeafe;
  padding: 0.2rem 0.65rem;
  color: #1e40af;
  font-size: 0.7rem;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

h1 {
  margin: 0.75rem 0 0;
  font-size: clamp(1.7rem, 4vw, 2.15rem);
  font-weight: 750;
  letter-spacing: -0.035em;
}

.inicio__fecha {
  margin: 0.35rem 0 0;
  color: #64748b;
  font-size: 0.92rem;
  text-transform: capitalize;
}

.inicio__descripcion {
  margin: 0.35rem 0 0;
  color: #475569;
  font-size: 0.9rem;
}

.inicio__tarjetas {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: stretch;
  gap: 1rem;
}

.tarjeta,
.inicio__tarjeta-simple {
  min-width: 0;
  border: 1px solid #e2e8f0;
  border-radius: 0.9rem;
  background: #fff;
  box-shadow: 0 1px 2px rgb(15 23 42 / 4%);
  padding: 1.25rem;
}

.tarjeta__encabezado {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.tarjeta__eyebrow {
  margin: 0 0 0.3rem;
  color: #64748b;
  font-size: 0.78rem;
  font-weight: 600;
}

.tarjeta h2 {
  margin: 0;
  color: #0f172a;
  font-size: 1.08rem;
  font-weight: 700;
}

.tarjeta__icono {
  display: grid;
  width: 2.4rem;
  height: 2.4rem;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 0.7rem;
  font-size: 0.75rem;
  font-weight: 800;
}

.tarjeta__icono--azul {
  background: #eff6ff;
  color: #1e40af;
}

.tarjeta__icono--verde {
  background: #ecfdf5;
  color: #047857;
}

.tarjeta__valor {
  margin: 1.25rem 0 0;
  color: #334155;
  font-size: 1rem;
  font-weight: 600;
}

.tarjeta__estado {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  margin: 1.15rem 0 0;
  border-radius: 999px;
  background: #fffbeb;
  padding: 0.42rem 0.75rem;
  color: #92400e;
  font-size: 0.9rem;
  font-weight: 700;
}

.tarjeta__estado--autorizado {
  background: #ecfdf5;
  color: #047857;
}

.tarjeta__estado--rechazado {
  background: #fef2f2;
  color: #b91c1c;
}

.tarjeta__punto {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: currentColor;
}

.tarjeta__ayuda {
  margin: 0.8rem 0 0;
  color: #64748b;
  font-size: 0.86rem;
  line-height: 1.5;
}

.cupos {
  display: grid;
  gap: 0.85rem;
  margin: 1rem 0 0;
  padding: 0;
  list-style: none;
}

.cupos__fila {
  display: grid;
  gap: 0.35rem;
}

.cupos__etiquetas {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  color: #334155;
  font-size: 0.79rem;
}

.cupos__etiquetas strong {
  color: #047857;
  font-size: 0.76rem;
  white-space: nowrap;
}

.cupos__etiquetas strong span {
  color: #64748b;
  font-weight: 500;
}

.cupos__etiquetas .cupos__sin-cupo {
  color: #94a3b8;
}

.cupos__barra {
  height: 0.4rem;
  overflow: hidden;
  border-radius: 999px;
  background: #e2e8f0;
}

.cupos__barra span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: #059669;
  transition: width 180ms ease;
}

.tarjeta--atajo {
  background: linear-gradient(135deg, #fff 0%, #f8fafc 100%);
}

.tarjeta--atajo .tarjeta__ayuda {
  max-width: 32rem;
  margin-top: 0.7rem;
}

.atajo__nota {
  display: inline-flex;
  margin-top: 1.1rem;
  border-radius: 999px;
  background: #f1f5f9;
  padding: 0.35rem 0.65rem;
  color: #334155;
  font-size: 0.78rem;
  font-weight: 600;
}

.inicio__error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin: 0 0 1rem;
  border: 1px solid #fecaca;
  border-radius: 0.7rem;
  background: #fef2f2;
  padding: 0.75rem 1rem;
  color: #991b1b;
  font-size: 0.88rem;
}

.inicio__error button {
  flex: 0 0 auto;
  border: 0;
  background: transparent;
  color: #991b1b;
  font: inherit;
  font-weight: 700;
  text-decoration: underline;
  cursor: pointer;
}

.inicio__error button:disabled {
  cursor: wait;
  opacity: 0.6;
}

.inicio__tarjeta-simple {
  color: #475569;
  line-height: 1.6;
}

.inicio__tarjeta-simple p {
  margin: 0;
}

@media (max-width: 760px) {
  .inicio__tarjetas {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (prefers-reduced-motion: reduce) {
  .cupos__barra span {
    transition: none;
  }
}
</style>
