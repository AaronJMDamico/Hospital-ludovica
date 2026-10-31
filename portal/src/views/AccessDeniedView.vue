<template>
  <main class="acceso-denegado" aria-labelledby="titulo-acceso-denegado">
    <section class="mensaje" role="alert">
      <p class="codigo">403</p>
      <h1 id="titulo-acceso-denegado">Acceso denegado</h1>
      <p class="descripcion">
        Tu usuario no tiene permisos para acceder a esta sección.
      </p>
      <RouterLink class="volver" :to="{ name: 'home' }">
        Volver al inicio
      </RouterLink>
    </section>
  </main>
</template>

<style scoped>
.acceso-denegado {
  display: grid;
  min-height: 100vh;
  place-items: center;
  padding: 1.5rem;
  background: #f3f4f6;
  color: #1f2937;
  font-family: Arial, sans-serif;
}

.mensaje {
  width: min(100%, 32rem);
  padding: 2.5rem 2rem;
  border-radius: 0.75rem;
  background: #fff;
  box-shadow: 0 10px 25px rgb(15 23 42 / 10%);
  text-align: center;
}

.codigo {
  margin: 0 0 0.5rem;
  color: #b91c1c;
  font-size: 1rem;
  font-weight: 700;
  letter-spacing: 0.12em;
}

h1 {
  margin: 0;
  font-size: clamp(1.75rem, 5vw, 2.25rem);
}

.descripcion {
  margin: 1rem 0 1.5rem;
  line-height: 1.5;
}

.volver {
  display: inline-block;
  padding: 0.75rem 1rem;
  border-radius: 0.375rem;
  background: #1d4ed8;
  color: #fff;
  font-weight: 700;
  text-decoration: none;
}

.volver:hover,
.volver:focus-visible {
  background: #1e40af;
}

.volver:focus-visible {
  outline: 3px solid #93c5fd;
  outline-offset: 3px;
}
</style>
