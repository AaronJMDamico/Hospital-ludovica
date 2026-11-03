# Justificación técnica del almacenamiento del token en el portal

## 1. Decisión adoptada

En la aplicación pública (`portal/`), el token de acceso (`Bearer`) emitido por la API (`POST /api/auth/login` y `POST /api/auth/google`) y los datos básicos no sensibles del usuario (`GET /api/auth/me`) se almacenan en **`sessionStorage`** (centralizado en `portal/src/services/tokenStorage.js` y sincronizado reactivamente con Pinia en `portal/src/stores/auth.js`), acompañado de una vigencia en el servidor de **8 horas** (`API_TOKEN_TTL_HOURS=8`).

---

## 2. Comparativa de alternativas y análisis de riesgos

Para definir dónde almacenar el token en el cliente se evaluaron las cuatro opciones estándar en aplicaciones SPA:

| Alternativa | Persistencia | Alcance entre pestañas | Riesgo ante XSS | Riesgo ante CSRF | Comportamiento ante recarga (F5) |
|---|---|---|---|---|---|
| **Memoria (estado JS / Pinia)** | Solo mientras viva el contexto de ejecución de la página. | Aislado por pestaña. | Bajo/Medio (no persiste en APIs de almacenamiento del navegador, aunque un script inyectado en ejecución podría interceptar requests). | Nulo (se envía por header `Authorization`). | **Se pierde la sesión** al recargar la página o ante un refresh accidental en la tablet. |
| **`sessionStorage` (Elegida)** | Dura mientras la pestaña/ventana permanezca abierta; se borra automáticamente al cerrarla. | **Aislado por pestaña** (otra pestaña del mismo origen no comparte la sesión). | Medio/Alto (accesible desde JavaScript si existiera una vulnerabilidad XSS). | **Nulo** (el navegador no lo adjunta automáticamente; se envía explícitamente en el header `Authorization: Bearer`). | **Conserva la sesión** ante recargas de página durante todo el turno. |
| **`localStorage`** | Persistente en disco de forma indefinida hasta que se borre explícitamente, incluso cerrando el navegador o reiniciando el dispositivo. | Compartido entre todas las pestañas y ventanas del mismo origen. | **Alto** (cualquier XSS puede leer el token incluso días después si el usuario olvidó cerrar sesión). | Nulo (se envía por header `Authorization`). | Conserva la sesión indefinidamente. |
| **Cookies (`HttpOnly; Secure; SameSite`)** | Configurable (de sesión o con expiración). | Compartido entre todas las pestañas del navegador. | Bajo para lectura directa del token si es `HttpOnly` (aunque un atacante con XSS igual puede ejecutar `fetch()` autenticados desde el navegador). | **Medio/Alto** (el navegador envía la cookie automáticamente en cada request al dominio, exigiendo protección CSRF adicional y configuración CORS con `credentials: 'include'`). | Conserva la sesión. |

### Detalle de cada opción

1. **Memoria (variables en JavaScript / Pinia sin persistencia)**
   - *Ventaja*: el token no queda escrito en `Web Storage` ni en cookies.
   - *Desventaja crítica operativa*: en las tablets del **Sector Comedor** o en las computadoras de los **Jefes de Servicio**, cualquier recarga accidental de la página (gesto *pull-to-refresh* en la tablet, tecla `F5` o reconexión del navegador) destruye el estado en memoria y obliga al operador a volver a ingresar sus credenciales en medio del despacho de comidas.

2. **`localStorage`**
   - *Ventaja*: sobrevive a recargas y al cierre del navegador.
   - *Riesgo inaceptable en equipos compartidos*: en un hospital donde las computadoras de los servicios y las tablets del comedor son **dispositivos compartidos por distintos turnos**, si un operador cierra la ventana del navegador creyendo que salió del sistema sin tocar *"Cerrar sesión"*, el token seguiría guardado en disco. El operador del turno siguiente abriría el navegador y encontraría la sesión anterior abierta (o expuesta a extracción).

3. **Cookies**
   - *Ventaja*: con el flag `HttpOnly` el valor crudo del token no puede leerse mediante `document.cookie`.
   - *Riesgos y desventajas arquitectónicas*:
     - La API fue diseñada bajo el estándar de autenticación explícita por encabezado `Authorization: Bearer <token>` sin estado de sesión por cookies (a diferencia de la aplicación privada `admin/`, que sí usa cookies de sesión y tokens CSRF).
     - Usar cookies introduciría vulnerabilidad a ataques **CSRF (Cross-Site Request Forgery)** dado que el navegador las adjunta automáticamente, además de compartir forzadamente la misma sesión entre todas las pestañas abiertas del navegador.

4. **`sessionStorage` (Opción seleccionada)**
   - **Equilibrio entre seguridad y operación continua**: mantiene activa la sesión durante las **8 horas del turno** en la tablet del Sector Comedor incluso si el operador refresca la pantalla (`F5`), pero **elimina automáticamente el token apenas se cierra la pestaña o el navegador**, reduciendo drásticamente el riesgo de sesiones huérfanas en terminales compartidas del hospital.
   - **Aislamiento por pestaña**: cada pestaña tiene su propio `sessionStorage` independiente, evitando colisiones si en un puesto de trabajo se abre más de una instancia.
   - **Inmunidad frente a CSRF**: al enviarse manualmente en el header `Authorization: Bearer <token>` desde `httpClient.js`, ningún sitio externo puede forzar al navegador a enviar credenciales automáticamente.

---

## 3. Medidas de mitigación implementadas

Dado que el principal vector de riesgo de `sessionStorage` es **XSS (Cross-Site Scripting)**, el sistema implementa las siguientes defensas en profundidad:

1. **Escapado automático en el cliente**: todas las vistas de Vue 3 interpolan datos con `{{ ... }}` sin utilizar `v-html` con contenido no confiable, impidiendo la inyección de scripts en el DOM.
2. **No exposición del token**:
   - El token jamás se incluye en parámetros de URL (query strings o rutas), evitando que quede registrado en el historial del navegador, logs de servidores o encabezados `Referer`.
   - El token nunca se renderiza en pantalla ni se imprime por `console.log` / `console.error`.
3. **Almacenamiento seguro en el servidor**: el backend nunca guarda el token en texto plano; almacena únicamente su hash `SHA-256` en la tabla de tokens de acceso.
4. **Expiración acotada al turno (`API_TOKEN_TTL_HOURS=8`) y revocación inmediata**:
   - Cada token tiene una vida útil limitada para cubrir un turno operativo completo en las tablets del Sector Comedor y luego caduca automáticamente.
   - Al cerrar sesión (`POST /api/auth/logout`), el token se marca como `revocado = True` en la base de datos y se ejecuta `limpiarSesion()` en el cliente (`sessionStorage.removeItem`).
   - Ante cualquier respuesta `401` de la API (token expirado, revocado o usuario desactivado), el interceptor global de `httpClient.js` borra inmediatamente la sesión local y redirige a `/login` conservando la ruta destino (`?redirect=...`).