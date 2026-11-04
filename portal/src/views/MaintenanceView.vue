<script setup>
/** Presenta el aviso público mientras el portal está en mantenimiento. */
defineProps({
  mensaje: { type: String, default: '' },
})
</script>

<template>
  <main class="pantalla-mantenimiento" aria-labelledby="titulo-mantenimiento">
    <section class="aviso-mantenimiento" role="status">
      <p class="etiqueta">Servicio temporalmente no disponible</p>
      <h1 id="titulo-mantenimiento">Estamos realizando tareas de mantenimiento</h1>
      <p class="mensaje">
        {{ mensaje || 'El sitio se encuentra en mantenimiento. Intente nuevamente más tarde.' }}
      </p>
    </section>
  </main>
</template>

<style scoped>
.pantalla-mantenimiento {
  display: grid;
  min-height: 100vh;
  place-items: center;
  padding: 1.5rem;
  background: #f3f4f6;
  color: #1f2937;
}

.aviso-mantenimiento {
  width: min(100%, 42rem);
  padding: 2.5rem 2rem;
  border-radius: 0.75rem;
  background: #fff;
  box-shadow: 0 10px 25px rgb(15 23 42 / 10%);
  text-align: center;
}

.etiqueta {
  margin: 0 0 0.75rem;
  color: #4b5563;
  font-size: 0.875rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

h1 {
  margin: 0;
  font-size: clamp(1.75rem, 5vw, 2.25rem);
}

.mensaje {
  margin: 1rem 0 0;
  line-height: 1.6;
  white-space: pre-line;
}
</style>
