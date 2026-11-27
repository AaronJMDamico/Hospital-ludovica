# Documentación de la API

> API JSON que usan las interfaces operativas del sistema (Jefe de Servicio, Servicio de Alimentación y Sector Comedor). El Administrador trabaja en la aplicación privada y no usa la API.


## 1. Convenciones

- **URL base**: `/api`. En desarrollo: `http://localhost:5000/api`.
- **Formato**: todas las respuestas son JSON. Los pedidos con body (por ejemplo el login) deben enviarse con `Content-Type: application/json`.
- **Fechas**: ISO 8601 en UTC, terminadas en `Z` (por ejemplo `2026-10-11T02:15:30.123456Z`).
- **Autenticación**: token Bearer en el header `Authorization: Bearer <token>`. Todos los endpoints lo exigen, salvo el login, `/api/health` y `GET /api/configuration`.
- **Roles con acceso**: `Jefe de Servicio`, `Servicio de Alimentacion` y `Sector Comedor`. Son los nombres exactos que devuelve la API (sin tilde en "Alimentacion"). Un usuario con otro rol no puede usar la API.

### Formato de error

Todos los errores tienen la misma forma. `detalles` es opcional y su estructura depende del endpoint:

- **Objeto**: errores por campo (`{"email": "El email es obligatorio."}`) o por dominio (`detalles.fechas`, `detalles.personas`, `detalles.residentes`).
- **Lista de textos**: un mensaje por cada problema del body. Es lo que devuelven los 400 de `/api/authorizations/*`.

Los clientes deben aceptar ambas formas.

```json
{
  "error": {
    "codigo": 400,
    "mensaje": "Solicitud inválida",
    "detalles": {"email": "El email es obligatorio."}
  }
}
```

Ejemplo con lista de textos:

```json
{
  "error": {
    "codigo": 400,
    "mensaje": "Solicitud inválida",
    "detalles": ["'fecha_modificacion' es obligatoria."]
  }
}
```

### Códigos HTTP

| Código | Cuándo se usa                                                                                                                                  |
|---|------------------------------------------------------------------------------------------------------------------------------------------------|
| 200 | La operación se realizó correctamente.                                                                                                         |
| 201 | El recurso se creó correctamente.                                                                                                              |
| 400 | Datos faltantes o inválidos.                                                                                                                   |
| 401 | Falta el token o no es válido (inventado, vencido, revocado o de un usuario bloqueado). El mensaje es siempre el mismo, sin indicar el motivo. |
| 403 | El usuario está autenticado pero su rol no tiene acceso a la API o no tiene el permiso necesario.                                              |
| 404 | El recurso no existe.                                                                                                                          |
| 405 | El método HTTP no está permitido para esa ruta.                                                                                                |
| 409 | La operación entra en conflicto con el estado actual (por ejemplo, un cupo repetido, una comida ya entregada o un pedido modificado, rechazado o de un día anterior mientras se revisaba). |
| 500 | Error interno del servidor. No incluye detalles internos.                                                                                      |
| 503 | El modo mantenimiento está activo para la API; también puede indicar que un servicio externo necesario no está disponible.                     |

Fuera del modo mantenimiento, las reglas de autenticación y permisos se evalúan en este orden: **401** (token) → **403** (rol y permiso) → reglas propias del endpoint (400, 404, etc.).

### Modo mantenimiento

Cuando el modo mantenimiento está activo, todos los endpoints de `/api`, excepto `GET /api/configuration` y las solicitudes `OPTIONS` (incluidas las de preflight CORS), responden **503**. El cuerpo sigue el formato estándar de error e incluye el mensaje configurado en Ajustes del sistema. Si ese mensaje está vacío, se devuelve: `El sitio se encuentra en mantenimiento. Intente nuevamente más tarde.`

El 503 se evalúa antes de autenticar la solicitud: también se aplica a `POST /api/auth/login` y a los endpoints protegidos, tanto si se envía un token válido como si no se envía token. Las solicitudes `OPTIONS` no quedan bloqueadas para que el navegador pueda completar el preflight CORS.

```json
{
  "error": {
    "codigo": 503,
    "mensaje": "El sitio se encuentra en mantenimiento. Intente nuevamente más tarde."
  }
}
```


## 2. Configuración

Se define con variables de entorno (ver `.env.example`).

| Variable | Por defecto | Descripción |
|---|---|---|
| `API_TOKEN_TTL_HOURS` | `8` | Horas de vigencia de un token. Tiene que ser un número positivo; si no, la aplicación no arranca. |
| `API_CORS_ORIGINS` | `http://localhost:5173,https://grupo17.proyecto2026.linti.unlp.edu.ar` | Orígenes permitidos para CORS, separados por coma. Vacía deshabilita CORS. No admite `*`: si se define, la aplicación no arranca. |
| `GOOGLE_CLIENT_ID` | — | Client ID de OAuth 2.0 de Google Identity Services usado para verificar la audiencia (`aud`) de los ID tokens en `POST /api/auth/google`. |

**CORS**: solo se aplica a las rutas `/api`. Se permiten los métodos `GET`, `POST`, `PUT`, `DELETE` y `OPTIONS`, y los headers `Authorization` y `Content-Type`. Un origen que no está en la lista no recibe los headers de CORS.


## 3. Autenticación

El cliente inicia sesión con email y contraseña (`POST /api/auth/login`) o con una cuenta de Google (`POST /api/auth/google`), 
recibe un token y lo envía en cada pedido. El token:

- Dura lo configurado en `API_TOKEN_TTL_HOURS`.
- Se guarda en la base solo como hash (SHA-256); el texto plano se entrega una única vez, en el login.
- Deja de valer si vence, si se cierra la sesión, si se bloquea al usuario o si su rol deja de tener acceso a la API.
- Un mismo usuario puede tener varias sesiones abiertas a la vez.
- En el portal (`portal/`), el token se almacena en `sessionStorage` (ver justificación técnica y análisis de riesgos en [`almacenamiento_token.md`](./almacenamiento_token.md)).

### POST /api/auth/login

Inicia sesión. Es público.

**Body**

```json
{"email": "ana.perez@hospital.gob.ar", "password": "mi-contraseña"}
```

- `email`: texto obligatorio, hasta 120 caracteres, sin caracteres de control. Se normaliza (espacios y mayúsculas).
- `password`: texto obligatorio, hasta 128 caracteres.

**Respuesta 200**

```json
{
  "token": "u3Gq...",
  "tipo": "Bearer",
  "expira": "2026-10-11T02:15:30.123456Z",
  "usuario": {
    "id": 3,
    "nombre": "Ana",
    "apellido": "Pérez",
    "email": "ana.perez@hospital.gob.ar",
    "rol": {"id": 2, "nombre": "Jefe de Servicio"},
    "sector": {"id": 5, "nombre": "Quirofano"}
  }
}
```

`sector` es `null` para los roles que no tienen sector.

**Errores**

| Código | Motivo |
|---|---|
| 400 | El body no es un objeto JSON, o `email` / `password` faltan o son inválidos (`detalles` indica el campo). |
| 401 | Email o contraseña incorrectos. Se devuelve el mismo código y mensaje si el email no existe o si pertenece a un rol sin acceso al portal (por ejemplo, `Administrador`), para no revelar la validez de la cuenta ni su rol. |
| 403 | La cuenta operativa está bloqueada (solo se informa si el rol tiene acceso al portal y la contraseña es correcta). |

### POST /api/auth/google

Inicia sesión mediante Google Identity Services verificando el ID token en el servidor. Es público.

El servidor valida con `google-auth` la firma, el emisor (`accounts.google.com` / `https://accounts.google.com`), el vencimiento (`exp`/`iat`) y que la audiencia (`aud`) coincida con `GOOGLE_CLIENT_ID`. Luego comprueba que el email esté verificado por Google y corresponda a un usuario ya registrado en el sistema, activo y con rol operativo (no realiza alta automática de usuarios).

**Body**

```json
{"id_token": "eyJhbGciOiJSUzI1NiIs..."}
```

- `id_token`: texto obligatorio (JWT emitido por Google Identity Services), hasta 4096 caracteres.

**Respuesta 200**

Devuelve exactamente la misma estructura que `POST /api/auth/login` (`token`, `tipo`, `expira` y `usuario`).

```json
{
  "token": "u3Gq...",
  "tipo": "Bearer",
  "expira": "2026-10-11T02:15:30.123456Z",
  "usuario": {
    "id": 3,
    "nombre": "Ana",
    "apellido": "Pérez",
    "email": "ana.perez@hospital.gob.ar",
    "rol": {"id": 2, "nombre": "Jefe de Servicio"},
    "sector": {"id": 5, "nombre": "Quirofano"}
  }
}
```

**Errores**

| Código | Motivo |
|---|---|
| 400 | El body no es un objeto JSON, o `id_token` falta, está vacío o supera el largo máximo (`detalles` indica el campo). |
| 401 | El ID token de Google es inválido o está vencido (firma inválida, emisor incorrecto, expirado o audiencia distinta de `GOOGLE_CLIENT_ID`). |
| 403 | El email de Google no está verificado, la cuenta operativa está desactivada/bloqueada o la cuenta no está habilitada para operar en el portal (no pertenece a un usuario registrado o tiene rol sin acceso, como `Administrador`, devolviendo el mismo mensaje genérico sin distinguir el motivo). |
| 503 | `GOOGLE_CLIENT_ID` no está configurado en el servidor o no se pudieron obtener los certificados públicos de Google. |

### POST /api/auth/logout

Cierra la sesión: revoca el token usado en el pedido. Las demás sesiones del usuario siguen activas.

**Respuesta 200**

```json
{"mensaje": "Sesión cerrada correctamente."}
```

**Errores**: 401 (token no válido), 403 (el rol ya no tiene acceso a la API).

### GET /api/auth/me

Devuelve el usuario del token, con la misma estructura que el campo `usuario` del login.

**Errores**: 401 (token no válido), 403 (el rol ya no tiene acceso a la API).

### Ejemplo

```bash
# Iniciar sesión
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "ana.perez@hospital.gob.ar", "password": "mi-contraseña"}'

# Usar el token
curl http://localhost:5000/api/auth/me \
  -H "Authorization: Bearer <token>"
```

En PowerShell hay que usar `curl.exe` en lugar de `curl`.


## 4. Endpoints

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `/api/health` | Público | Verifica que la API está activa. |
| POST | `/api/auth/login` | Público | Inicia sesión y devuelve un token. |
| POST | `/api/auth/google` | Público | Inicia sesión con un ID token de Google y devuelve un token. |
| POST | `/api/auth/logout` | Usuario autenticado | Revoca el token usado. |
| GET | `/api/auth/me` | Usuario autenticado | Devuelve el usuario del token. |
| GET | `/api/sectors` | Servicio de Alimentación y Sector Comedor | Lista los sectores. |
| GET | `/api/sectors/{id}` | Servicio de Alimentación y Sector Comedor | Devuelve un sector. |
| GET | `/api/menu-types` | Los tres roles | Lista los tipos de menú. |
| GET | `/api/food-types` | Roles con permiso de consulta de comidas autorizadas | Lista los tipos de comida disponibles para filtros. |
| GET | `/api/personnel-types` | Los tres roles | Lista los tipos de personal. |
| GET | `/api/configuration` | Público | Devuelve los ajustes generales necesarios para las interfaces. |
| GET | `/api/quotas` | Roles autenticados con permiso de consulta | Lista los cupos (el Jefe de Servicio solo ve los de su sector). |
| GET | `/api/quotas/{id}` | Roles autenticados con permiso de consulta | Devuelve un cupo (el Jefe de Servicio, solo de su sector). |
| POST | `/api/quotas` | Servicio de Alimentación | Crea un cupo. |
| PUT | `/api/quotas/{id}` | Servicio de Alimentación | Reemplaza sector, comida y cantidad de un cupo. |
| GET | `/api/personnel` | Los tres roles operativos | Busca y lista personal con filtros y paginación. |
| GET | `/api/personnel/{id}` | Los tres roles operativos | Devuelve el detalle de una persona dentro del alcance del usuario. |
| GET | `/api/sectors/{id}/personnel` | Los tres roles operativos | Lista el personal asignado a un sector. |
| POST | `/api/personnel` | Jefe de Servicio y Servicio de Alimentacion | Crea una persona respetando las reglas de tipo y sector. |
| PUT | `/api/personnel/{id}` | Jefe de Servicio y Servicio de Alimentacion | Modifica una persona y permite cambiar su tipo según las reglas del rol. |
| DELETE | `/api/personnel/{id}` | Jefe de Servicio y Servicio de Alimentacion | Elimina físicamente o desactiva una persona según su historial. |
| GET | `/api/requests` | Jefe de Servicio | Lista pedidos del sector, con filtros, paginación y resumen. |
| POST | `/api/requests` | Jefe de Servicio | Crea pedidos diarios nominados para un rango de fechas. |
| GET | `/api/requests/{id}` | Jefe de Servicio | Devuelve un pedido del sector con sus nominaciones. |
| PUT | `/api/requests/{id}` | Jefe de Servicio | Reemplaza las nominaciones de un pedido confirmado. |
| GET | `/api/authorizations` | Servicio de Alimentación | Lista pedidos para autorizar con filtros, o las fechas con pedidos con `agrupar=fecha`. |
| GET | `/api/authorization-dates` | Servicio de Alimentación | Devuelve las fechas del rango que tienen pedidos, con cantidades por estado, y las fechas con pedidos más cercanas a cada lado del rango. |
| GET | `/api/authorizations/{request_id}` | Servicio de Alimentación | Devuelve el detalle de un pedido para su autorización. |
| PUT | `/api/authorizations/{request_id}` | Servicio de Alimentación | Autoriza un pedido o corrige su autorización, con control de versión por `fecha_modificacion`. |
| POST | `/api/authorizations/{request_id}/reject` | Servicio de Alimentación | Rechaza un pedido con motivo obligatorio. |
| POST | `/api/resident-lunches` | Servicio de Alimentación | Genera los almuerzos de los residentes ya autorizados para una fecha o un rango. |
| DELETE | `/api/requests/{id}` | Jefe de Servicio | Elimina un pedido confirmado. |
| GET | `/api/authorized-meals` | Servicio de Alimentación y Sector Comedor | Lista las comidas autorizadas y si ya fueron entregadas. |
| GET | `/api/authorized-meals/{person_id}` | Servicio de Alimentación y Sector Comedor | Devuelve las comidas autorizadas de una persona en una fecha. |
| POST | `/api/deliveries` | Sector Comedor | Registra la entrega de una comida a una o varias personas. |
| GET | `/api/deliveries` | Servicio de Alimentación y Sector Comedor | Lista las entregas registradas. |
| GET | `/api/deliveries/{id}` | Servicio de Alimentación y Sector Comedor | Devuelve el detalle de una entrega. |
| GET | `/api/deliveries/summary` | Servicio de Alimentación y Sector Comedor | Devuelve el resumen diario de entregas frente a comidas autorizadas. |
| GET | `/api/summaries/requests` | Jefe de Servicio y Servicio de Alimentación | Resumen de pedidos por fecha, sector, estado y comida (Jefe limitado a su sector). |
| GET | `/api/summaries/requests/export` | Servicio de Alimentación | Exporta el resumen de pedidos en formato CSV. |
| GET | `/api/summaries/deliveries` | Servicio de Alimentación y Sector Comedor | Resumen de comidas entregadas por fecha, sector, comida, menú y personal. |
| GET | `/api/summaries/deliveries/export` | Servicio de Alimentación y Sector Comedor | Exporta el resumen de entregas en formato CSV. |
| GET | `/api/summaries/quotas` | Servicio de Alimentación | Resumen de cupos asignados vs. utilizados y desvíos por sector. |
| GET | `/api/summaries/quotas/export` | Servicio de Alimentación | Exporta el resumen de cupos en formato CSV. |

"Usuario autenticado" es cualquier usuario con token válido y rol con acceso a la API. Con un rol sin permiso para el endpoint, la respuesta es 403.

### GET /api/personnel

Busca y lista personal. Por defecto devuelve únicamente personas activas. El
resultado se pagina con un máximo de 25 elementos por página.

**Parámetros de query**

| Parámetro | Descripción |
|---|---|
| `dni` | Coincidencia parcial por DNI. |
| `nombre` | Filtra por nombre. |
| `apellido` | Filtra por apellido. |
| `q` | Búsqueda combinada por nombre y apellido; se conserva para compatibilidad con la pantalla web. |
| `sector` | Id del sector. |
| `tipo_personal` | Id o nombre del tipo de personal. |
| `estado` | `activo` (predeterminado), `inactivo` o `todos`. |
| `page` | Página solicitada. |
| `per_page` | Cantidad solicitada, entre 1 y 25. |

Para un Jefe de Servicio el backend fuerza el alcance a personal fijo de su
sector y residentes sin sector, independientemente de los filtros enviados.
Servicio de Alimentación y Sector Comedor pueden consultar todos los sectores.

**Respuesta 200**

```json
{
  "items": [
    {
      "id": 7,
      "dni": "30111222",
      "nombre": "Ana",
      "apellido": "Pérez",
      "activo": true,
      "tipo_personal": {"id": 1, "nombre": "personal fijo"},
      "tipo_menu": {"id": 1, "nombre": "general"},
      "sector": {"id": 3, "nombre": "Sector Comedor"}
    }
  ],
  "total": 1,
  "pagina": 1,
  "paginas": 1,
  "por_pagina": 25
}
```

**Errores**: 400 si los filtros son inválidos; 401 si el token no es válido;
403 si falta el permiso o el Jefe no tiene sector asignado.

### POST /api/personnel

Crea una persona y la deja activa. El body requiere `dni`, `nombre`,
`apellido`, `tipo_personal_id` y `tipo_menu_id`. Para Personal Fijo también
requiere `sector_id`; los Residentes no deben tener sector.

Servicio de Alimentacion puede crear Personal Fijo de cualquier sector y
Residentes. Un Jefe de Servicio solo puede crear Personal Fijo en su propio
sector; si envía un sector ajeno, el backend rechaza la operación. El sector
del Jefe se toma del usuario autenticado.

**Errores**: 400 si los datos son inválidos; 401 si el token no es válido;
403 si el Jefe intenta crear un Residente o usar otro sector; 409 si el DNI
ya existe.

### GET /api/personnel/{person_id}

Devuelve el detalle de una persona. Un Jefe de Servicio solo puede consultar
personal fijo de su sector o residentes sin sector.

**Errores**: 401 si el token no es válido; 403 si la persona está fuera del
alcance del Jefe; 404 si no existe.

### GET /api/sectors/{sector_id}/personnel

Lista el personal **activo** asignado al sector indicado (sector actual).
Acepta los filtros de `GET /api/personnel`, pero `sector` y `estado` se
ignoran: el sector viene de la ruta y el estado siempre es `activo`. No
acepta `fecha`; si se envía, se ignora. Solo incluye personal fijo cuyo
sector es ese. Los residentes no tienen sector, así que no aparecen aquí
(sí aparecen en `GET /api/personnel` para un Jefe). Un Jefe de Servicio solo
puede solicitar su propio sector.

**Errores**: 400 si los filtros son inválidos; 401 si el token no es válido;
403 si el Jefe solicita un sector ajeno; 404 si el sector no existe.

### PUT /api/personnel/{person_id}

Reemplaza los datos de una persona. El body requiere `dni`, `nombre`,
`apellido`, `tipo_personal_id` y `tipo_menu_id`. Para Personal Fijo también
requiere `sector_id`; los Residentes deben enviarse sin sector.

Servicio de Alimentacion puede modificar cualquier persona. Un Jefe de
Servicio solo puede modificar Personal Fijo de su propio sector y no puede
convertirlo en Residente ni trasladarlo a otro sector. Servicio de
Alimentacion puede realizar las transiciones Personal Fijo ↔ Residente; al
pasar a Residente se elimina el sector y al pasar a Personal Fijo el sector
es obligatorio.

**Errores**: 400 si los datos son inválidos; 401 si el token no es válido;
403 si la persona o el sector están fuera del alcance del Jefe; 404 si la
persona no existe; 409 si el DNI ya pertenece a otra persona.

### DELETE /api/personnel/{person_id}

Elimina una persona si no tiene solicitudes ni entregas históricas asociadas.
Si tiene historial, conserva el registro y lo marca como inactivo (`activo =
false`) para preservar la trazabilidad.

Un Jefe de Servicio solo puede operar sobre Personal Fijo de su propio sector.
Servicio de Alimentacion puede operar sobre cualquier persona.

**Respuesta 200**

```json
{"id": 7, "eliminado": false, "activo": false}
```

`eliminado` es `true` cuando se realizó una baja física. En ese caso `activo`
se devuelve como `null` porque el registro ya no existe.

**Errores**: 401 si el token no es válido; 403 si la persona está fuera del
alcance del Jefe; 404 si no existe; 409 si no se puede eliminar por registros
asociados.

### GET /api/requests

Lista únicamente los pedidos del sector asociado al usuario autenticado. El sector no se toma de parámetros del cliente. Los resultados se ordenan por fecha descendente y se paginan con un máximo de 25 pedidos por página.

**Parámetros de query**

| Parámetro | Valores | Descripción |
|---|---|---|
| `fecha_inicio` | `AAAA-MM-DD` | Incluye pedidos desde esta fecha. |
| `fecha_fin` | `AAAA-MM-DD` | Incluye pedidos hasta esta fecha. |
| `tipo_comida` | `Desayuno`, `Almuerzo`, `Merienda`, `Cena` | Incluye pedidos que tengan esa comida. |
| `tipo_menu` | ID entero o `general`, `vegetariano`, `celiaco` | Incluye pedidos con al menos una solicitud de ese menú. Acepta nombres sin distinguir mayúsculas y espacios exteriores. |
| `estado` | `Confirmado`, `Autorizado`, `Rechazado` | Filtra por estado. |
| `page` | Entero | Página solicitada. |

Los nombres de `tipo_menu` se comparan sin distinguir mayúsculas y luego de quitar espacios exteriores. Un ID que no existe, un nombre no reconocido o un valor que no sea un ID entero ni un nombre válido devuelve 400.

El resumen refleja todos los resultados que coinciden con los filtros, no solo los de la página actual. `pedidos` y `por_estado` cuentan pedidos que tienen al menos una solicitud que satisface los filtros; `por_tipo_comida` cuenta solo las nominaciones que los satisfacen. Los totales de cada pedido también consideran únicamente las nominaciones coincidentes. Si se envían `tipo_comida` y `tipo_menu` juntos, ambos deben cumplirse en la misma solicitud. Esta combinación en una misma solicitud es un criterio del equipo, no definido por el enunciado.

**Respuesta 200**

```json
{
  "items": [
    {
      "id": 12,
      "sector": {"id": 3, "nombre": "Quirofano"},
      "fecha_pedido": "2026-10-12",
      "estado": "Confirmado",
      "fecha_creacion": "2026-10-01T12:00:00Z",
      "fecha_modificacion": null,
      "totales": {
        "solicitadas": 1,
        "autorizadas": null,
        "por_tipo_comida": [
          {
            "tipo_comida": "Almuerzo",
            "solicitadas": 1,
            "regulares": 1,
            "excepciones": 0,
            "autorizadas": 0,
            "no_autorizadas": 0
          }
        ]
      }
    }
  ],
  "total": 1,
  "resumen": {
    "pedidos": 1,
    "por_estado": [{"estado": "Confirmado", "pedidos": 1}],
    "por_tipo_comida": [{"tipo_comida": "Almuerzo", "solicitadas": 1}]
  },
  "pagina": 1,
  "paginas": 1,
  "por_pagina": 25
}
```

**Errores**: 400 si una fecha, comida, tipo de menú o estado no es válido (`detalles` indica el campo); 401 o 403 por autenticación o permisos.

### POST /api/requests

Crea un pedido por cada día del período inclusivo para el sector del Jefe autenticado. Un sector solo puede tener un pedido por fecha; el período se crea completo o no se crea ningún día. La fecha y el sector no se toman de un campo de sector enviado por el cliente.

**Body**

```json
{
  "periodicidad": "semanal",
  "fecha_inicio": "2026-10-12",
  "fecha_fin": "2026-10-18",
  "fechas_excluidas": ["2026-10-17", "2026-10-18"],
  "items": [
    {"persona_id": 7, "tipo_comida": "Almuerzo"}
  ]
}
```

`periodicidad` es obligatoria: `diaria` admite una fecha, `semanal` hasta 7 días y `mensual` hasta 31 días. El límite se calcula sobre todo el rango, incluidas las fechas excluidas. Se aplica la misma lista de nominaciones a cada fecha no excluida. Cada objeto de `items` admite solo `persona_id` y `tipo_comida`; no se envían `tipo_menu` ni `condicion`. También se admite el formato alternativo `detalle`, con una lista de ids de personas por nombre de comida. No se admite `sector_id`: si se envía, la respuesta es 400. El sector siempre se obtiene del Jefe autenticado.

`fechas_excluidas` es opcional y por defecto equivale a una lista vacía. Debe ser una lista de fechas válidas `AAAA-MM-DD`, sin repeticiones, todas dentro del rango, y debe quedar al menos un día para crear. Las fechas excluidas no generan pedidos y no se validan por fecha pasada, corte vencido, pedido existente ni conflicto de Residentes. El resto de las fechas conserva las validaciones y la atomicidad habitual. Esta ampliación de la API fue solicitada por el portal para permitir excluir días puntuales de cargas semanales o mensuales.

El servidor valida las fechas con su hora en la zona de negocio `America/Argentina/Buenos_Aires`. Para cada fecha, no se puede crear un pedido si ya pasó la fecha (`motivo`: `La fecha ya pasó.`) o si pasó el horario de corte del día anterior (`motivo`: `El horario de corte ya pasó.`). El horario de corte vigente se obtiene de la configuración (ver `GET /api/configuration`); hasta el límite inclusive se permite la operación. En un período se rechaza todo si una sola fecha está bloqueada.

El Jefe puede incluir residentes activos de cualquier sector y Personal Fijo activo de su propio sector. Cada pedido se crea en estado `Confirmado`. Para cada fecha y comida, las solicitudes son `Regular` en el orden de incorporación hasta completar el cupo vigente del sector; las siguientes son `Excepcion`. Cada persona ocupa una unidad, independientemente del menú. Sin cupo definido, todas quedan `Excepcion`. El menú se copia de la ficha de la persona al crear la solicitud. Los ítems se devuelven en orden de incorporación.

**Respuesta 201**: `{ "items": [<un pedido serializado por fecha>], "total": <cantidad de fechas> }`. Cada pedido incluye `id`, `sector`, `fecha_pedido`, `estado`, `fecha_creacion`, `fecha_modificacion`, `totales`, `items` y `motivo_rechazo`. Cada ítem incluye persona, comida, menú, condición y autorización; en pedidos Confirmados, `autorizada` y `cantidad_autorizada` son `null`.

**Validaciones y orden**: 401 por token → 403 por permiso/alcance del Jefe → 400 por body, incluida la validación de `fechas_excluidas` → 400 por periodicidad/rango → 400 por fecha pasada o corte vencido entre los días no excluidos → 400 por personas inválidas → validación del sector activo → 409 por fechas no excluidas ya ocupadas → 409 por conflictos de Residentes en fechas no excluidas. Los conflictos de fecha se consultan en conjunto y se devuelven todos, ordenados ascendentemente. Cualquier pedido existente del sector ocupa la fecha, sin importar su estado. El conflicto de Residentes se refiere a la misma persona, fecha y comida asignadas a otro sector; se excluyen pedidos Rechazados.

Un error 400 en `fechas_excluidas` se devuelve en `detalles.fechas_excluidas` como una lista de `{fecha, motivo}`. Se informa una sola vez cada problema, por ejemplo una fecha con formato inválido, fuera del rango o repetida; si se excluyen todos los días, se informa que debe quedar al menos uno sin excluir.

Ejemplo real de 409 por fechas ocupadas:

```json
{
  "error": {
    "codigo": 409,
    "mensaje": "Ya existe un pedido del sector para una o más fechas del período.",
    "detalles": {
      "fechas": [
        {"fecha": "2026-11-20", "request_id": 11},
        {"fecha": "2026-11-21", "request_id": 12},
        {"fecha": "2026-11-22", "request_id": 13}
      ]
    }
  }
}
```

Ejemplo real de 400 por corte:

```json
{
  "error": {
    "codigo": 400,
    "mensaje": "Una o más fechas del pedido ya no están habilitadas.",
    "detalles": {
      "fechas": [
        {"fecha": "2026-11-19", "motivo": "El horario de corte ya pasó."}
      ]
    }
  }
}
```

Ejemplo real de 400 por persona inactiva:

```json
{
  "error": {
    "codigo": 400,
    "mensaje": "Una o más personas no pueden incluirse.",
    "detalles": {
      "personas": [
        {
          "persona": {"id": 13, "nombre": "Luz", "apellido": "Díaz"},
          "motivo": "No se puede incluir personal inactivo."
        }
      ]
    }
  }
}
```

Ejemplo real de 409 por Residente asignado en otro sector:

```json
{
  "error": {
    "codigo": 409,
    "mensaje": "Una o más personas residentes ya tienen asignada esa comida en la fecha indicada.",
    "detalles": {
      "residentes": [
        {
          "persona": {"id": 14, "nombre": "Eva", "apellido": "Ruiz"},
          "fecha": "2026-11-25",
          "tipo_comida": "Almuerzo",
          "sector": {"id": 36, "nombre": "Residentes"}
        }
      ]
    }
  }
}
```

Si se envía `sector_id`, el body se rechaza con 400. Ejemplo real:

```json
{
  "error": {
    "codigo": 400,
    "mensaje": "Solicitud inválida",
    "detalles": {
      "cuerpo": "El cuerpo contiene campos no permitidos: sector_id.",
      "sector_id": "El sector se obtiene del usuario autenticado."
    }
  }
}
```

### GET /api/requests/{id}

Devuelve el pedido y su detalle nominado solo si pertenece al sector del Jefe autenticado. Cada ítem incluye persona, tipo de comida, menú guardado, condición y autorización. Los ítems se devuelven en orden de incorporación (`RequestDetail.id`). En un pedido Confirmado, `autorizada` y `cantidad_autorizada` son `null`; en los demás estados se serializan según el detalle de autorización.

La respuesta incluye `fecha_modificacion` en ISO 8601 UTC con `Z` (es `null` si nunca se modificó) y `motivo_rechazo`, que es `null` salvo para un pedido Rechazado con autorización asociada.

**Respuesta 200 — ejemplo real de un pedido Rechazado**

```json
{
  "id": 15,
  "sector": {"id": 3, "nombre": "Quirofano"},
  "fecha_pedido": "2026-11-26",
  "estado": "Rechazado",
  "fecha_creacion": "2026-11-14T01:59:23.332120Z",
  "fecha_modificacion": "2026-11-14T01:59:23.380542Z",
  "totales": {
    "solicitadas": 2,
    "regulares": 1,
    "excepciones": 1,
    "autorizadas": 0,
    "por_tipo_comida": [
      {"tipo_comida": "Almuerzo", "solicitadas": 2, "regulares": 1, "excepciones": 1, "autorizadas": 0, "no_autorizadas": 2}
    ],
    "por_tipo_menu": [
      {"tipo_menu": "general", "solicitadas": 1, "regulares": 1, "excepciones": 0, "autorizadas": 0, "no_autorizadas": 1},
      {"tipo_menu": "vegetariano", "solicitadas": 1, "regulares": 0, "excepciones": 1, "autorizadas": 0, "no_autorizadas": 1}
    ]
  },
  "items": [
    {
      "id": 45,
      "persona": {"id": 11, "dni": "99110001", "nombre": "Ana", "apellido": "Pérez", "activo": true},
      "tipo_comida": {"id": 2, "nombre": "Almuerzo"},
      "tipo_menu": {"id": 1, "nombre": "general"},
      "condicion": "Regular",
      "autorizada": false,
      "cantidad_autorizada": 0
    },
    {
      "id": 46,
      "persona": {"id": 12, "dni": "99110002", "nombre": "Beto", "apellido": "Alonso", "activo": true},
      "tipo_comida": {"id": 2, "nombre": "Almuerzo"},
      "tipo_menu": {"id": 2, "nombre": "vegetariano"},
      "condicion": "Excepcion",
      "autorizada": false,
      "cantidad_autorizada": 0
    }
  ],
  "motivo_rechazo": "Cupo insuficiente"
}
```

**Validaciones y orden**: 401 por token → 403 por permiso/alcance → 403 si el pedido existe en otro sector → 404 si el pedido no existe. No valida la fecha de corte para una lectura.

### PUT /api/requests/{id}

Actualiza las nominaciones de un pedido Confirmado. El body admite `items` y el formato alternativo `detalle`, igual que POST, pero no requiere fechas. Si llega `sector_id`, el body se rechaza con 400. El pedido debe pertenecer al sector del Jefe autenticado.

Las filas existentes que siguen en el body conservan su orden de incorporación y el menú que ya tenían guardado; las filas eliminadas se quitan y las nuevas se agregan al final en el orden del body. El menú de una fila nueva se copia de la ficha actual de esa persona. Esta regla sigue que los cambios posteriores en la ficha no alteran las solicitudes ya registradas. Cada PUT exitoso actualiza `fecha_modificacion`, incluso si solo cambian los ítems.

En cada PUT se recalculan todas las condiciones `Regular`/`Excepcion` según el cupo vigente en ese momento, para cada comida por separado y en el orden de incorporación. Las primeras N solicitudes de cada comida son `Regular`; el resto, `Excepcion`. Si se quita una solicitud Regular, la primera Excepción de esa comida pasa a Regular. Los Residentes también ocupan una unidad del cupo. Sin cupo definido, todas quedan `Excepcion`. Cambiar el cupo por sí solo no altera pedidos guardados.

**Respuesta 200**: el pedido actualizado con el mismo formato de detalle de `GET /api/requests/{id}`. Los ítems están en orden de incorporación.

**Validaciones y orden**: 401 por token → 403 por permiso o porque el Jefe no tiene sector → 400 por body → 400 por persona inexistente/inactiva, Personal Fijo de otro sector o persona sin tipo permitido → validación de comida y sector activo → 404 si el pedido no existe → 403 si pertenece a otro sector → 409 si el estado no es Confirmado → 400 por fecha pasada/corte vencido → 400 si una fecha opcional del body no coincide con la del pedido → 409 por conflicto de Residente en otro sector. En la consulta de conflictos se excluye el pedido que se está editando.

Los conflictos de personas residentes se devuelven en `detalles.residentes`, con persona, fecha, comida y sector. Los errores por personas se devuelven en `detalles.personas`, con la persona y su motivo. El formato de error es el común de la API.

### DELETE /api/requests/{id}

Elimina el pedido y sus detalles únicamente mientras pertenezca al sector del Jefe autenticado, esté Confirmado y no haya vencido el horario de corte de su fecha. El corte es el día anterior a la fecha del pedido, se lee de la configuración vigente y se compara con la hora del servidor en `America/Argentina/Buenos_Aires`.

**Respuesta 204**: cuerpo vacío.

**Validaciones y orden**: 401 por token → 403 por permiso → 404 si no existe → 403 si pertenece a otro sector → 409 si está Autorizado/Rechazado → 400 si la fecha pasó o venció el corte. En consecuencia, el 409 por estado tiene prioridad sobre el 400 por corte.

Ejemplo real de 400 por corte:

```json
{
  "error": {
    "codigo": 400,
    "mensaje": "Una o más fechas del pedido ya no están habilitadas.",
    "detalles": {
      "fechas": [
        {"fecha": "2026-11-26", "motivo": "El horario de corte ya pasó."}
      ]
    }
  }
}
```

### Criterios de diseño no especificados en el enunciado

- Los pedidos Rechazados de otro sector no bloquean una solicitud de Residente; los demás estados sí.
- El 409 por estado Autorizado/Rechazado precede al 400 por corte en PUT y DELETE.
- Los Residentes incorporados por un Jefe consumen una unidad del cupo del sector. El enunciado solo exime del cupo a los almuerzos generados por el Servicio de Alimentación; la interpretación para los demás es del equipo.
- Los errores de dominio indican "cuáles" mediante `detalles.fechas`, `detalles.personas` y `detalles.residentes`. El enunciado no define la estructura; las descriptas arriba son del equipo.
- El enunciado solo fija el orden 401 → 403 → reglas propias del endpoint. El orden entre las demás validaciones es del equipo y es el indicado en la sección de cada endpoint (por ejemplo, en POST el corte se valida antes que las personas y los conflictos de fecha antes que los de Residentes).

### GET /api/health

```json
{"estado": "ok"}
```

### GET /api/sectors

Lista los sectores ordenados por nombre.

**Parámetros de query**

| Parámetro | Valores | Por defecto | Descripción |
|---|---|---|---|
| `estado` | `activo`, `todos` | `activo` | `todos` incluye los sectores inactivos. Cualquier otro valor responde 400. |

**Respuesta 200**

```json
{
  "items": [
    {"id": 1, "nombre": "Alimentacion", "descripcion": "Servicio de alimentación", "estado": "activo"}
  ],
  "total": 1
}
```

### GET /api/sectors/{id}

Devuelve un sector, esté activo o no (para poder consultar datos históricos). Incluye las fechas de creación y de última modificación (esta última puede ser `null`).

```json
{
  "id": 1,
  "nombre": "Alimentacion",
  "descripcion": "Servicio de alimentación",
  "estado": "activo",
  "fecha_creacion": "2026-10-01T12:00:00Z",
  "fecha_modificacion": null
}
```

**Errores**: 404 si el sector no existe.

### GET /api/menu-types

Lista completa de los tipos de menú (general, vegetariano y celiaco). Los nombres
se devuelven en minúsculas.

```json
{"items": [{"id": 1, "nombre": "general"}], "total": 1}
```

### GET /api/personnel-types

Lista completa de los tipos de personal. `requiere_sector` indica si las personas de ese tipo deben tener un sector asignado.

```json
{"items": [{"id": 1, "nombre": "residente", "requiere_sector": false}], "total": 1}
```

### GET /api/configuration

**Rol(es)**: cualquier usuario, autenticado o no. No requiere token.

**Entrada**: ninguna.

**Salida**: parámetros generales que necesitan las interfaces:

- `items_por_pagina`: cantidad de registros por página.
- `horario_desayuno_inicio`, `horario_desayuno_fin`, `horario_almuerzo_inicio`, `horario_almuerzo_fin`, `horario_merienda_inicio`, `horario_merienda_fin`, `horario_cena_inicio` y `horario_cena_fin`: horarios en texto `HH:MM`, en formato de 24 horas.
- `horario_corte`: hora límite del día anterior a la fecha del pedido para cargarlo, modificarlo o eliminarlo. Por ejemplo, con corte a las 18:00, el pedido del jueves puede cargarse, modificarse o eliminarse hasta el miércoles a las 18:00.
- `sitio_en_mantenimiento`: indica si el modo mantenimiento está activo.
- `mensaje_mantenimiento`: mensaje que se muestra mientras está activo.

**Respuesta 200**

```json
{
  "items_por_pagina": 25,
  "horario_desayuno_inicio": "07:00",
  "horario_desayuno_fin": "10:00",
  "horario_almuerzo_inicio": "12:00",
  "horario_almuerzo_fin": "15:00",
  "horario_merienda_inicio": "15:00",
  "horario_merienda_fin": "18:00",
  "horario_cena_inicio": "19:00",
  "horario_cena_fin": "22:00",
  "horario_corte": "18:00",
  "sitio_en_mantenimiento": false,
  "mensaje_mantenimiento": "El sitio se encuentra en mantenimiento. Intente nuevamente más tarde."
}
```

**Reglas de negocio**: los valores los administra el Administrador desde Ajustes del sistema. La respuesta solo incluye estos parámetros y no contiene datos sensibles. El endpoint responde 200 incluso con el modo mantenimiento activo para que el portal pueda mostrar esa pantalla antes del login.

**Errores**: ninguno por la entrada; si falta la fila de configuración, el código actual responde 500.

### GET /api/authorized-meals

Lista las comidas autorizadas: solo las solicitudes autorizadas de pedidos en estado Autorizado. Indica si cada una ya fue entregada. Está paginado según `items_por_pagina` (ver `/api/configuration`).

**Parámetros de query**: hay que enviar al menos uno.

| Parámetro | Valores | Descripción |
|---|---|---|
| `fecha` | `AAAA-MM-DD` | Fecha del pedido. |
| `fecha_inicio`, `fecha_fin` | `AAAA-MM-DD` | Rango inclusivo de fechas; ambos parámetros son obligatorios para CSV. |
| `dni` | Solo números, hasta 10 | DNI exacto de la persona. |
| `nombre` | Texto, hasta 80 | Búsqueda parcial en nombre o apellido. |
| `sector_id` | Entero | Sector del pedido. |
| `tipo_comida_id` | Entero | Tipo de comida. |
| `tipo_menu_id` | Entero | Tipo de menú de la solicitud. |
| `page` | Entero | Número de página. |

**Respuesta 200**

```json
{
  "items": [
    {
      "autorizacion_detalle_id": 12,
      "fecha": "2026-10-12",
      "sector": {"id": 3, "nombre": "Quirofano"},
      "persona": {"id": 7, "dni": "30111222", "nombre": "Ana", "apellido": "Pérez"},
      "tipo_comida": {"id": 2, "nombre": "Almuerzo"},
      "tipo_menu": {"id": 1, "nombre": "general"},
      "entregada": false,
      "entrega_id": null
    }
  ],
  "total": 1,
  "pagina": 1,
  "paginas": 1,
  "entregadas": 0
}
```

`entregada` es `true` si la comida ya tiene una entrega registrada, y en ese caso `entrega_id` trae el id de la entrega. `entregadas` cuenta solo las de la página actual.

**Errores**: 400 si no se envía ningún filtro o alguno es inválido (`detalles` indica el campo).

### GET /api/authorized-meals/{person_id}

Devuelve las comidas autorizadas de una persona en una fecha. `person_id` es el id del personal, no de un usuario.

**Parámetros de query**

| Parámetro | Valores | Por defecto | Descripción |
|---|---|---|---|
| `fecha` | `AAAA-MM-DD` | Fecha actual | Fecha de las comidas. |

**Respuesta 200**

```json
{
  "persona": {"id": 7, "dni": "30111222", "nombre": "Ana", "apellido": "Pérez"},
  "fecha": "2026-10-12",
  "items": [
    {
      "autorizacion_detalle_id": 12,
      "fecha": "2026-10-12",
      "sector": {"id": 3, "nombre": "Quirofano"},
      "persona": {"id": 7, "dni": "30111222", "nombre": "Ana", "apellido": "Pérez"},
      "tipo_comida": {"id": 2, "nombre": "Almuerzo"},
      "tipo_menu": {"id": 1, "nombre": "general"},
      "entregada": true,
      "entrega_id": 5
    }
  ],
  "total": 1
}
```

**Errores**: 400 si `fecha` tiene formato inválido; 404 si la persona no existe.

### POST /api/deliveries

Registra en una sola operación la entrega de una comida a una o varias personas. La fecha y hora de la entrega y el usuario del Sector Comedor los completa el servidor; si el cliente los envía, se ignoran. La fecha de la comida es la del día. Es todo o nada: si una persona no puede retirar, no se registra ninguna.

**Body**

```json
{
  "person_ids": [7, 8],
  "tipo_comida": "almuerzo",
  "responsable": 7
}
```

- `person_ids`: lista de ids de personal (entre 1 y 100, sin repetidos).
- `tipo_comida`: `desayuno`, `almuerzo`, `merienda` o `cena`.
- `responsable`: id de una persona registrada o `{ "dni", "nombre", "apellido" }`.
  El DNI de un tercero debe contener entre 7 y 10 dígitos.
  para un tercero no registrado. Es obligatorio si se incluyen varias personas y
  se asigna la persona incluida cuando el retiro es individual.
- El tipo de menú no se envía: se recupera de la autorización vigente de cada persona.

**Respuesta 201**

```json
{
  "id": 5,
  "fecha_hora": "2026-10-12T15:30:00.123456Z",
  "usuario": {"id": 4, "nombre": "Luis", "apellido": "Gómez"},
  "responsable": {"id": 7, "dni": "30111222", "nombre": "Ana", "apellido": "Pérez"},
  "items": [
    {
      "autorizacion_detalle_id": 12,
      "persona": {"id": 7, "dni": "30111222", "nombre": "Ana", "apellido": "Pérez"},
      "tipo_comida": {"id": 2, "nombre": "Almuerzo"},
      "tipo_menu": {"id": 1, "nombre": "general"}
    }
  ],
  "total": 1
}
```

**Errores**: 400 si faltan datos o alguna persona no tiene autorización vigente
para esa comida y fecha (`detalles.person_ids` indica cuáles); 409 si alguna
persona ya tiene esa comida entregada.

### Exportación CSV

`GET /api/authorized-meals?formato=csv`, `GET /api/summaries/requests?formato=csv`,
`GET /api/summaries/authorizations?formato=csv` y
`GET /api/summaries/deliveries?formato=csv` requieren el rol Servicio de
Alimentacion y los parámetros `fecha_inicio` y `fecha_fin`. Devuelven texto
`text/csv`, sin paginación. Las comidas autorizadas tienen las columnas
`apellido y nombre`, `DNI`, `sector`, `desayuno`, `almuerzo`, `merienda`,
`cena` y `tipo de menú`. En rangos de varios días se genera una fila por
persona, fecha y sector para no mezclar comidas de días o sectores distintos.
Los resúmenes conservan sus totales y agrupamientos.

### GET /api/deliveries

Lista las entregas registradas, las más recientes primero. Está paginado según `items_por_pagina` (ver `/api/configuration`). Todos los filtros son opcionales.

**Parámetros de query**

| Parámetro | Valores | Descripción |
|---|---|---|
| `fecha` | `AAAA-MM-DD` | Día de la entrega (en UTC). |
| `sector_id` | Entero | Entregas que incluyen alguna comida de pedidos de ese sector. |
| `tipo_comida_id` | Entero | Entregas que incluyen alguna comida de ese tipo. |
| `page` | Entero | Número de página. |

**Respuesta 200**

```json
{
  "items": [
    {
      "id": 5,
      "fecha_hora": "2026-10-12T15:30:00.123456Z",
      "usuario": {"id": 4, "nombre": "Luis", "apellido": "Gómez"},
      "responsable": {"id": 7, "dni": "30111222", "nombre": "Ana", "apellido": "Pérez"},
      "items": [
        {
          "autorizacion_detalle_id": 12,
          "persona": {"id": 7, "dni": "30111222", "nombre": "Ana", "apellido": "Pérez"},
          "tipo_comida": {"id": 2, "nombre": "Almuerzo"},
          "tipo_menu": {"id": 1, "nombre": "general"}
        }
      ],
      "total": 1
    }
  ],
  "total": 1,
  "pagina": 1,
  "paginas": 1
}
```

**Errores**: 400 si `fecha` o algún id tiene formato inválido (`detalles` indica el campo).

### GET /api/deliveries/{id}

Devuelve el detalle completo de una entrega, con la misma estructura que cada elemento de `items` del listado.

**Errores**: 404 si la entrega no existe.

### GET /api/deliveries/summary

Devuelve el resumen del día con totales autorizados y entregados agrupados por
tipo de comida y tipo de menú. Está disponible para Sector Comedor y Servicio
de Alimentacion. Acepta `fecha` (por defecto, el día actual), `sector_id` y
`tipo_comida_id`.

### GET /api/summaries/requests

Devuelve el total de comidas solicitadas. Acepta `desde`/`hasta` o
`fecha_inicio`/`fecha_fin`, `sector_id`, `tipo_comida_id`, `tipo_menu_id`,
`estado` (`Confirmado`, `Autorizado` o `Rechazado`), `condicion`
(`regular`, `excepcion` o `todas`) y `agrupar` (`dia`, `semana`,
`mes`, `sector`, `comida`, `tipo_menu`, `condicion`).
`tipo_comida` se acepta como alias compatible de `comida`.

**Respuesta 200**

```json
{
  "resumen": "pedidos",
  "filtros": {
    "desde": "2026-11-01",
    "hasta": "2026-11-13",
    "sector_id": null,
    "tipo_comida_id": null,
    "tipo_menu_id": null,
    "estado": null,
    "agrupar": ["condicion"],
    "condicion": "todas"
  },
  "totales": {"pedidas": 42},
  "resultados": [
    {"grupo": {"condicion": "Regular"}, "pedidas": 30}
  ],
  "totales_por_condicion": {
    "regular": {"totales": {"pedidas": 30}, "resultados": []},
    "excepcion": {"totales": {"pedidas": 7}, "resultados": []},
    "residentes": {"totales": {"pedidas": 5}, "resultados": []},
    "general": {"totales": {"pedidas": 42}, "resultados": []}
  }
}
```

Los almuerzos del sector `Residentes` generados por Servicio de Alimentación
no tienen condición y se informan aparte, pero forman parte de `general`.
La respuesta también incluye `graficos` con series agregadas por `sector`,
`menu`, `comida` y `temporal`. El agrupamiento de `comida` usa el nombre
de cada tipo de comida. El agrupamiento de `temporal` utiliza el único valor
temporal indicado en `agrupar`: `dia`, `semana` o `mes` (por defecto, `dia`).
Cada fila contiene `pedidas`, `autorizadas` y
`entregadas`; estas series se calculan en el servidor y no contienen datos
nominales. Los resúmenes de autorizaciones y entregas devuelven la misma
estructura de gráficos.
Errores: 400 por filtros o agrupamiento inválidos; 403 sin permiso o jefe sin
sector. Con `formato=csv`, se requieren `fecha_inicio` y `fecha_fin`, y el
rol debe ser Servicio de Alimentacion.

### GET /api/summaries/authorizations

Devuelve comidas pedidas, autorizadas y su diferencia. Tiene los mismos filtros
que el resumen de solicitudes y está disponible exclusivamente para Servicio de Alimentacion.
La respuesta contiene `pedidas`, `autorizadas` y `diferencia` (= pedidas -
autorizadas), además de `totales_por_condicion` cuando `condicion=todas`.
Con `formato=csv`, se requieren `fecha_inicio` y `fecha_fin`.

### GET /api/summaries/deliveries

Devuelve comidas autorizadas, entregadas y su diferencia. Tiene los mismos
filtros que el resumen de solicitudes y está disponible exclusivamente para Servicio de
Alimentacion.
La respuesta contiene `autorizadas`, `entregadas` y `diferencia` (= autorizadas
- entregadas), además de `totales_por_condicion` cuando `condicion=todas`.
Con `formato=csv`, se requieren `fecha_inicio` y `fecha_fin`.

**Errores comunes de `GET /api/summaries/*`**

| Código | Motivo |
|---|---|
| 400 | Fecha, id, condición, formato o agrupamiento inválido; también si el CSV no recibe `fecha_inicio` y `fecha_fin`. |
| 401 | Falta el token o no es válido. |
| 403 | El usuario no tiene `resumen_index`, el rol no puede consultar ese resumen o no corresponde exportar CSV. |

### Cupos

Un cupo define cuántas personas de un sector pueden pedirse como solicitudes **Regulares** para un tipo de comida. Las personas que excedan ese número quedan como **Excepción**. El módulo de pedidos usa el cupo para marcar cada solicitud. Los cupos se consultan desde la API y se crean y modifican con el rol Servicio de Alimentación; la aplicación web no ofrece operaciones sobre cupos.

Reglas generales:

- Hay como máximo **un cupo por sector y tipo de comida**.
- El cupo es independiente del tipo de menú: cada persona ocupa una unidad aunque el menú sea General, Vegetariano o Celiaco.
- Un sector sin cupo definido equivale a cupo 0 (todas sus solicitudes serían Excepción).
- Los cupos existentes y su historial se conservan; no hay operación de borrado.
- Modificar un cupo no es retroactivo: las solicitudes ya registradas conservan su condición Regular o Excepción.

**Formato de un cupo**

```json
{
  "id": 1,
  "sector": {"id": 5, "nombre": "Quirofano"},
  "comida": "Almuerzo",
  "cantidad": 10,
  "fecha_creacion": "2026-10-11T12:00:00Z",
  "fecha_modificacion": null
}
```

- `comida` es el nombre del tipo de comida: `Desayuno`, `Almuerzo`, `Merienda` o `Cena`. Al filtrar por este campo se ignoran espacios y mayúsculas.
- `fecha_modificacion` es `null` hasta la primera modificación.

**Permisos**

| Rol | Listar y consultar | Crear y modificar |
|---|---|---|
| Administrador | Cupos de todos los sectores | Sí |
| Servicio de Alimentación | Cupos de todos los sectores | Sí |
| Jefe de Servicio | Solo los de su propio sector | No |
| Sector Comedor | Cupos de todos los sectores | No |

El sector del Jefe de Servicio se toma siempre del usuario autenticado. Un Jefe sin sector asignado recibe 403 al listar y al consultar un cupo existente.

### GET /api/quotas

Lista los cupos paginados, ordenados por nombre de sector y, dentro de cada sector, por tipo de comida (Desayuno, Almuerzo, Merienda, Cena).

**Parámetros de query** (todos opcionales)

| Parámetro | Valores | Descripción |
|---|---|---|
| `sector` | id de sector (entero) | Filtra por sector. |
| `comida` | `Desayuno`, `Almuerzo`, `Merienda`, `Cena` | Filtra por tipo de comida. |
| `page` | entero | Número de página (por defecto 1). |

La cantidad de elementos por página sale de `items_por_pagina` en los ajustes del sistema (ver `GET /api/configuration`).

**Alcance del Jefe de Servicio**: sin `sector` se listan los cupos de su sector; con `sector` igual al propio funciona igual; con el de otro sector responde 403.

**Respuesta 200**

```json
{
  "items": [
    {
      "id": 1,
      "sector": {"id": 5, "nombre": "Quirofano"},
      "comida": "Almuerzo",
      "cantidad": 10,
      "fecha_creacion": "2026-10-11T12:00:00Z",
      "fecha_modificacion": null
    }
  ],
  "total": 1,
  "pagina": 1,
  "paginas": 1,
  "por_pagina": 25
}
```

`total` es la cantidad de cupos que cumplen los filtros (no solo los de la página).

**Errores**: 400 (`sector` no es un entero o `comida` no es una comida válida), 401, 403 (rol sin acceso, Jefe sin sector o Jefe que pide el sector de otro).

### GET /api/quotas/{id}

Devuelve un cupo, con el formato de arriba.

**Errores**: 401, 403 (rol sin acceso, Jefe sin sector o Jefe que consulta un cupo de otro sector), 404 (el cupo no existe; también para el Jefe).

### POST /api/quotas

Crea un cupo. Solo Servicio de Alimentación (permiso `cupo_new`).

**Body**

```json
{"sector": 5, "comida": "Almuerzo", "cantidad": 5}
```

- `sector`: id de un sector existente y activo (entero).
- `comida`: `Desayuno`, `Almuerzo`, `Merienda` o `Cena` (se ignoran espacios y mayúsculas).
- `cantidad`: entero mayor que cero.

**Respuesta 201**: el cupo creado, con el formato de arriba. Cada alta y modificación queda registrada en la auditoría con el usuario que la hizo.

**Errores**

| Código | Motivo |
|---|---|
| 400 | El body no es un objeto JSON, algún campo falta o es inválido (detalles indica el campo), o el sector no existe, está inactivo o es Residentes. |
| 401 | Falta el token o no es válido. |
| 403 | El rol no tiene acceso a la API o no tiene el permiso `cupo_new`. |
| 409 | Ya existe un cupo para ese sector y esa comida. |

### PUT /api/quotas/{id}

Reemplaza sector, comida y cantidad de un cupo. Solo Servicio de Alimentación (permiso `cupo_update`). El body tiene los mismos campos que el POST. No es retroactivo: los pedidos, las solicitudes y su condición Regular o Excepción no cambian.

**Respuesta 200**: el cupo actualizado, con el formato de arriba.

**Sin validación frente a lo entregado**: la modificación solo se aplica a los
pedidos que se registren después del cambio. No afecta pedidos ni entregas
existentes, así que la cantidad puede ser menor a lo ya entregado en el período.

**Errores**

| Código | Motivo |
|---|---|
| 400 | El body no es válido, la cantidad no es mayor que cero, o el sector no existe, está inactivo o es Residentes (detalles indica el campo). |
| 401 | Falta el token o no es válido. |
| 403 | El rol no tiene acceso a la API o no tiene el permiso `cupo_update`. |
| 404 | El cupo no existe (se verifica antes de validar el body). |
| 409 | Ya existe otro cupo para ese sector y ese tipo de comida. |

`DELETE /api/quotas/{id}` no está implementado y responde 405. No hay interfaz web para administrar cupos.

### Autorización de pedidos

Rol: Servicio de Alimentación (permiso `pedido_autorizar`; el rechazo usa `pedido_rechazar`). Jefe de Servicio y Sector Comedor reciben 403.

Estados de un pedido: Confirmado (pendiente), Autorizado y Rechazado. Un pedido Rechazado es definitivo: no se autoriza ni se corrige. Un pedido Autorizado puede corregirse mientras sea de hoy o de una fecha futura y ninguna de sus comidas haya sido entregada. Los pedidos de días anteriores no se autorizan, corrigen ni rechazan. "Hoy" se calcula en la zona horaria de Buenos Aires.

Las cantidades pedidas (solicitudes) no cambian; solo cambia su decisión de autorización.

#### GET /api/authorizations

Filtros (query, opcionales): fecha_desde, fecha_hasta (AAAA-MM-DD), sector_id, tipo_comida_id, tipo_menu_id, condicion (regular|excepcion; también se acepta "excepción" con tilde), estado (confirmado|autorizado|rechazado), pagina, por_pagina (máx. 25), agrupar=fecha.

Comida, menú y condición se evalúan sobre la misma solicitud: un pedido coincide si tiene al menos una solicitud que cumple todos esos filtros a la vez. Los almuerzos de residentes generados por el Servicio de Alimentación no tienen condición, por lo que nunca coinciden con el filtro `condicion`.

Con agrupar=fecha devuelve solo las fechas del rango que tienen pedidos, con fecha, pedidos, pendientes, autorizados, rechazados y solo_lectura. Exige fecha_desde y fecha_hasta.

Sin agrupar, la salida es {items, pagina, por_pagina, total, paginas}. Cada item tiene id, fecha, sector, estado, solo_lectura y totales (pedidas, autorizadas, por_comida_menu). autorizadas es null mientras el pedido está pendiente. solo_lectura es true cuando la fecha del pedido es anterior a hoy (zona horaria de Buenos Aires): es informativo para la interfaz y no reemplaza la validación del servidor, que sigue respondiendo 409 al intentar autorizar o rechazar esos pedidos.

Errores: 400 si los filtros son inválidos (incluido un valor de condicion fuera de regular|excepcion) o si falta el rango con agrupar=fecha.

#### GET /api/authorization-dates

Devuelve todas las fechas del rango que tienen pedidos, con fecha, pedidos, pendientes, autorizados, rechazados y solo_lectura, en {items, total, hoy, anterior, siguiente}. Exige fecha_desde y fecha_hasta (AAAA-MM-DD) y admite los mismos filtros opcionales de sector, comida, menú, condición y estado que GET /api/authorizations, combinados igual que allí.

anterior es la fecha con pedidos (según los mismos filtros recibidos) inmediatamente previa a fecha_desde, y siguiente es la fecha con pedidos inmediatamente posterior a fecha_hasta. Ambas tienen formato AAAA-MM-DD, o son null si no existe ninguna. Se usan para saltar entre períodos con datos aunque estén fuera del rango consultado: con el rango de un día o de una semana devuelven los períodos vecinos, y con la grilla de un mes devuelven las fechas con pedidos más cercanas a ese mes. Esta ampliación de la API fue solicitada por el portal para poder navegar a períodos con pedidos cuando el mes visible no tiene ninguno.

Errores: 400 si falta fecha_desde o fecha_hasta o si algún filtro es inválido (incluido un valor de condicion fuera de regular|excepcion).

#### GET /api/authorizations/{request_id}

Detalle del pedido: lo mismo que el listado, más:

- `creado_por_id`: id del usuario que creó el pedido.
- `fecha_modificacion`: ISO 8601 con `Z`, o `null` si el pedido nunca se modificó. Es la versión que hay que devolver en el PUT.
- `resolucion`: `usuario_id`, `fecha_hora` y `motivo_rechazo`. Es `null` si el pedido está pendiente; `motivo_rechazo` solo tiene valor en pedidos rechazados.
- `solicitudes`: una por persona y comida, ordenadas por tipo de comida, apellido y nombre. Cada una tiene:
  - `detalle_id`: id que se usa en el PUT.
  - `persona`: `id`, `dni`, `nombre` y `apellido`.
  - `tipo_comida` y `tipo_menu`: nombres en texto.
  - `condicion`: `"Regular"` o `"Excepcion"` (sin tilde). Es `null` en los almuerzos de residentes generados por el Servicio de Alimentación, que no tienen condición.
  - `autorizada`: `null` mientras el pedido está pendiente. En pedidos autorizados o rechazados es `true` o `false`; en un pedido rechazado todas son `false`.

`totales.por_comida_menu` es una lista de `{tipo_comida, tipo_menu, pedidas, autorizadas}`. Las cantidades pedidas y autorizadas se informan por separado y las autorizadas son `null` mientras el pedido está pendiente.

```json
{
  "id": 21,
  "fecha": "2026-11-20",
  "sector": {"id": 5, "nombre": "Quirofano"},
  "estado": "Confirmado",
  "solo_lectura": false,
  "totales": {
    "pedidas": 2,
    "autorizadas": null,
    "por_comida_menu": [
      {"tipo_comida": "Almuerzo", "tipo_menu": "general", "pedidas": 2, "autorizadas": null}
    ]
  },
  "creado_por_id": 3,
  "resolucion": null,
  "fecha_modificacion": "2026-11-18T14:05:11.123456Z",
  "solicitudes": [
    {
      "detalle_id": 45,
      "persona": {"id": 11, "dni": "99110001", "nombre": "Ana", "apellido": "Pérez"},
      "tipo_comida": "Almuerzo",
      "tipo_menu": "general",
      "condicion": "Regular",
      "autorizada": null
    },
    {
      "detalle_id": 46,
      "persona": {"id": 12, "dni": "99110002", "nombre": "Beto", "apellido": "Alonso"},
      "tipo_comida": "Almuerzo",
      "tipo_menu": "general",
      "condicion": "Excepcion",
      "autorizada": null
    }
  ]
}
```

**Errores**: 404 si el pedido no existe.

#### PUT /api/authorizations/{request_id}

Body:
```json
{
  "fecha_modificacion": "2026-10-12T15:30:00.123456Z",
  "solicitudes": [{"detalle_id": 12, "autorizada": true}]
}
```

`fecha_modificacion` es obligatoria y debe enviarse tal como la devuelve el GET. Si el pedido nunca se modificó, el valor es `null`: la clave debe enviarse igual, y su ausencia es un 400. Debe ser texto ISO 8601 con zona horaria (terminado en `Z`) o `null`.

`solicitudes` debe ser una lista no vacía de objetos `{"detalle_id": <entero positivo>, "autorizada": <true|false>}`, sin `detalle_id` repetidos. `autorizada` debe ser un booleano real (no `0`, `1` ni texto). Debe incluir todas las solicitudes del pedido: tanto las que se autorizan como las que no (`false`), porque el servidor recibe el estado final completo y no un cambio parcial. Las cantidades autorizadas se calculan en el servidor. La operación es todo o nada.

Si el pedido se modificó después de abrirlo (por ejemplo, porque el Jefe agregó o quitó personas), la operación se rechaza para que se revise la versión actual.

La salida es el pedido actualizado, con el mismo formato que el detalle.

**Errores**: 400 si el body es inválido, falta `fecha_modificacion`, una solicitud no pertenece al pedido o faltan solicitudes; 404 si el pedido no existe; 409 si el pedido está `Rechazado`, es de un día anterior, tiene comidas ya entregadas o `fecha_modificacion` no coincide con la actual del pedido.

**Orden de validación**: 401 por token → 403 por permiso → 400 por body (objeto JSON, `fecha_modificacion` y forma de `solicitudes`) → 404 si el pedido no existe → 409 si está `Rechazado`, es de un día anterior o tiene comidas ya entregadas → 409 si `fecha_modificacion` no coincide → 400 si una solicitud no pertenece al pedido o faltan solicitudes.

#### POST /api/authorizations/{request_id}/reject

Body:
```json
{"motivo": "texto de hasta 255 caracteres"}
```

El motivo es obligatorio. Rechaza un pedido pendiente (Confirmado), pasando su estado a Rechazado. Si el pedido ya estaba Autorizado, responde 409 (para dejarlo sin efecto se corrige su autorización con PUT /api/authorizations/{request_id}).

La salida es el pedido en estado Rechazado, con el mismo formato que el detalle (`GET /api/authorizations/{request_id}`): el motivo queda en `resolucion.motivo_rechazo` y todas las solicitudes figuran como `autorizada: false`. El rechazo no puede deshacerse.

Errores: 400 si el body no es un objeto JSON o si el motivo falta, no es texto, queda vacío tras quitar espacios o supera los 255 caracteres; 404 si el pedido no existe; 409 si el pedido ya estaba Autorizado o Rechazado, es de un día anterior o tiene comidas ya entregadas.

Orden de validación: 401 por token → 403 por permiso → 400 por body y motivo → 404 si el pedido no existe → 409 por estado, día anterior o comidas ya entregadas.

#### Uso desde el portal (pantalla de revisión de un pedido)

| Acción del usuario | Endpoint | Manejo en la interfaz |
|---|---|---|
| Abrir el pedido | `GET /api/authorizations/{id}` | Muestra el detalle nominado. Con `solo_lectura: true` o estado `Rechazado` no ofrece acciones. |
| Autorizar o corregir | `PUT /api/authorizations/{id}` | Envía todas las solicitudes y la `fecha_modificacion` que vio el usuario. Reemplaza la pantalla por la respuesta. |
| Rechazar | `POST /api/authorizations/{id}/reject` | Solo en pedidos pendientes de fecha vigente. Exige motivo antes de enviar. |
| Cualquier `409` | — | Informa el conflicto, descarta los cambios sin guardar y recarga el pedido con `GET`. |

Si el pedido ya tiene comidas entregadas (`tiene_entregas: true`), no admite correcciones y la API responde 409 si se intenta modificarlo.

### POST /api/resident-lunches

Genera los almuerzos de los residentes para una fecha o un rango de fechas. Rol: Servicio de Alimentación (permiso `pedido_autorizar`). Jefe de Servicio y Sector Comedor reciben 403.

Por cada residente activo y cada fecha del rango, registra un almuerzo ya autorizado en el pedido del sector Residentes de esa fecha. Si ese pedido ya existe, agrega solo los residentes que faltan. No consume cupos de ningún sector y sus solicitudes no tienen condición Regular/Excepción. Los almuerzos aparecen en `GET /api/authorized-meals` como los de cualquier otro sector.

El sector Residentes lo crea el Administrador, igual que cualquier otro sector. No tiene Jefes de Servicio ni cupos asociados.

**Body**

```json
{
  "fecha_inicio": "2026-10-12",
  "fecha_fin": "2026-10-14",
  "excluir_person_ids": [7]
}
```

- `fecha_inicio`: obligatoria, formato `AAAA-MM-DD`.
- `fecha_fin`: opcional. Si no se envía, es igual a `fecha_inicio`. El rango admite hasta 31 días.
- `excluir_person_ids`: opcional. Lista de ids de personal que no reciben almuerzo en ninguna fecha del rango.

**Reglas**

- Se omite a quien ya tenga el almuerzo de esa fecha en un pedido de cualquier sector que no esté Rechazado, incluido el propio sector Residentes. Por eso una corrida repetida no genera duplicados.
- Cada operación queda registrada en la auditoría con el usuario, la fecha y la hora.

**Respuesta 201** (o 200 si todas las personas fueron omitidas)

```json
{
  "generados": 2,
  "fechas": ["2026-10-12", "2026-10-13"],
  "omitidos": [
    {"person_id": 7, "fecha": "2026-10-12", "motivo": "Excluida por la solicitud."},
    {"person_id": 9, "fecha": "2026-10-13", "motivo": "Ya tiene el almuerzo asignado en el pedido del sector Quirofano."}
  ]
}
```

- `generados`: cantidad de almuerzos creados.
- `fechas`: fechas en las que se creó o amplió un pedido del sector Residentes.
- `omitidos`: una entrada por cada persona y fecha que no recibió almuerzo, con su motivo.

**Errores**

| Código | Motivo |
|---|---|
| 400 | Falta `fecha_inicio`, alguna fecha tiene formato inválido, `fecha_fin` es anterior a `fecha_inicio`, el rango supera 31 días, `excluir_person_ids` no es una lista de ids válida, la fecha es anterior a hoy, o no existe el sector Residentes o está inactivo. |
| 401 | Falta el token o no es válido. |
| 403 | El rol no es Servicio de Alimentación. |
| 409 | El pedido del sector Residentes de alguna fecha ya existe pero no está autorizado. |


## 5. Cómo agregar un endpoint protegido

Las rutas de la API se definen sobre el blueprint `api_bp` (`app/controllers/api/`) y se importan al final de `app/controllers/api/__init__.py`. Los decoradores están en `app/utils/api/decorators.py`.

```python
from flask import jsonify

from app.controllers.api import api_bp
from app.utils.api.decorators import (
    api_permission_required,
    sector_del_jefe,
    token_required,
)


@api_bp.get("/requests")
@token_required
@api_permission_required("pedido_index")
def listar_pedidos():
    sector_id = sector_del_jefe()  # None si no es Jefe de Servicio
    ...
    return jsonify({"items": []}), 200
```

- **Orden de los decoradores**: primero la ruta, después `@token_required` y después `@api_permission_required("modulo_accion")`. Los permisos se asignan a cada rol en `app/database/seeds.py`.
- **Usuario autenticado**: dentro de la vista está en `g.current_user`.
- **Alcance por sector**: el sector de un Jefe de Servicio se obtiene siempre con `sector_del_jefe()`, nunca de un parámetro que mande el cliente. Devuelve `None` para los demás roles y responde 403 si el Jefe no tiene sector asignado.
- **Errores**: se devuelven con `api_error(codigo, mensaje, detalles=None)` de `app/utils/api_errors.py`, para mantener el formato común.


## 6. Pruebas

Los tests de la API están en `admin/tests/`, en los archivos que siguen. Para ejecutarlos, desde la carpeta `admin`:

```bash
poetry run pytest tests/test_api_acceso.py tests/test_api_endpoints.py tests/test_api_cupos.py
```

| Archivo | Qué cubre |
|---|---|
| `test_api_acceso.py` | Tokens (emisión, vencimiento, revocación), login, logout, consulta del usuario autenticado, permisos por rol y alcance por sector. |
| `test_api_endpoints.py` | Errores en JSON, que la aplicación privada no cambia, datos generales (sectores, tipos de menú, tipos de personal y configuración) y CORS. |
| `test_api_cupos.py` | Cupos: acceso por rol, alcance por sector del Jefe de Servicio, filtros, orden y paginación; altas y modificaciones (validación, duplicados, entregado hoy, auditoría) y permisos de escritura. Usa `tests/cupos_helpers.py`. |
| `test_api_comidas_autorizadas.py` | Consulta de comidas autorizadas: filtros, estado de entrega, pedidos no autorizados y permisos por rol. |
| `test_api_entregas.py` | Registro y consulta de entregas: acceso por rol, validación, autorización vigente, duplicados, auditoría y concurrencia (la prueba con PostgreSQL requiere `TEST_DATABASE_URL`). |

Las funciones y fixtures compartidos están en `tests/api_helpers.py`, por ejemplo `api_auth("Sector Comedor")`, que crea un usuario, inicia sesión en la API y devuelve el header `Authorization` listo para usar.

Al agregar un endpoint nuevo conviene sumar sus tests en alguno de estos dos archivos, según corresponda: si trata de quién puede acceder, en `test_api_acceso.py`; si trata de lo que devuelve, en `test_api_endpoints.py`.
