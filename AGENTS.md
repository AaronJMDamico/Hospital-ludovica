# AGENTS.md — Guía para asistentes de IA

> Archivo de referencia para IAs (OpenCode, Copilot, Cursor, Claude Code, etc.) que trabajen
> sobre este repositorio. Léelo completo antes de modificar código. Si algo de este documento
> deja de ser cierto, actualízalo junto con el cambio.

## 1. Qué es el proyecto

Repositorio del **Grupo 17** (Proyecto 2026, LINTI - UNLP): aplicación web para digitalizar el
circuito de solicitud, autorización y entrega de comidas del Servicio de Alimentación y
Dietética del Hospital "Sor María Ludovica". El repositorio contiene dos aplicaciones:

- `admin/`: aplicación privada Flask/Jinja para el Administrador y backend de la API JSON.
- `portal/`: SPA pública para Jefe de Servicio, Servicio de Alimentación y Sector Comedor; consume
  la API de Flask y no accede directamente a PostgreSQL.

Documentación de negocio (leer antes de tocar lógica):
- `documents/proposito_del_proyecto.md` — objetivos, roles y reglas del dominio.
- `documents/api_docs/api.md` — especificación de la API JSON (fuente de verdad de la API).

## 2. Stack tecnológico

**Backend y aplicación privada (`admin/`)**: **Python** ≥ 3.14 + **Poetry** · **Flask 3**
(SQLAlchemy + Flask-Migrate, WTForms/CSRF, sesiones en filesystem, bcrypt) · **PostgreSQL** ·
**Jinja2 + Tailwind CSS 4 + Flowbite** (Node.js compila el CSS de Flask).

**Aplicación pública (`portal/`)**: **JavaScript + Vue 3.5.x + Vite + Vue Router + Pinia** · npm ·
Tailwind CSS 4, integrado en Vite mediante `@tailwindcss/vite` e importado desde
`portal/src/assets/main.css`. El portal se comunica con Flask mediante la API JSON.

## 3. Comandos esenciales

Todos los comandos de Python se ejecutan **desde la carpeta `admin/`**:

```bash
# Instalar dependencias de desarrollo (una vez por clone)
poetry install
npm install

# Servidor de desarrollo (dos terminales)
npm run watch:css                                  # recompila CSS al guardar
poetry run flask --app web:create_app --debug run  # Flask en http://localhost:5000

# CSS para producción (minificado)
npm run build:css

# Base de datos (requiere DATABASE_URL y SECRET_KEY en el entorno; ver §5)
poetry run flask --app web:create_app init-db     # crea tablas
poetry run flask --app web:create_app seed        # carga datos iniciales (idempotente)

# Migraciones (Flask-Migrate / Alembic) — preferir ante cambios de esquema
poetry run flask --app web:create_app db migrate -m "descripcion"
poetry run flask --app web:create_app db upgrade
```

En cada `create_app()`, la aplicación aplica las migraciones pendientes (o completa
una base previa creada con `init-db`) y ejecuta `run_seeds()`. Esto incluye los
datos demo y el Administrador inicial cuando todavía no existe; el usuario de base
de datos necesita permisos de escritura y de modificación del esquema.

Para despliegues, instalar solo dependencias de la aplicación con `poetry install --only main`.

Los comandos del portal se ejecutan desde `portal/`:

```bash
npm install       # instala las dependencias del portal según package-lock.json
npm run dev       # inicia Vite para desarrollo
npm run build     # genera los archivos estáticos en dist/
npm run preview   # sirve localmente el build de producción
```

El portal debe compilarse con `npm run build` antes de desplegarlo. No editar manualmente `portal/dist/`.

## 4. Arquitectura y convenciones

### Ubicaciones clave de `admin/`

- `src/web/__init__.py` — `create_app()` (application factory), `PUBLIC_ENDPOINTS` y registro de
  blueprints.
- `app/controllers/` — blueprints web, un paquete por módulo; `api/` es la API JSON (`api_bp`,
  prefijo `/api`).
- `app/services/` — lógica de negocio compartida por web y API.
- `app/forms/` — WTForms (validación server-side).
- `app/database/models/` — modelos SQLAlchemy (un archivo por agregado);
  `app/database/seeds.py` — datos iniciales y `PERMISOS_POR_ROL`;
  `app/database/transaction.py` — helper `transaccion()` (commit/rollback).
- `app/utils/decorators.py` — decoradores de permiso web; `app/utils/api/` — decoradores de token
  y permiso, `api_error`, CORS y validators de la API.
- `src/web/templates/` — Jinja2; componentes y macros reutilizables en `components/` y `macros/`.
- `static/src/input.css` — fuente de Tailwind; `static/dist/` es generado con npm (no editar a mano).
- `migrations/versions/` — migraciones de Alembic.

### Ubicaciones clave de `portal/`

- `package.json` y `package-lock.json` — dependencias y scripts de npm. Respetar el requisito del
  issue de fijar versiones exactas en `package.json` y conservar actualizado el lockfile.
- `vite.config.js` — plugins y configuración de Vite.
- `src/main.js` y `src/App.vue` — entrada y raíz de la SPA.
- `src/router/index.js` — rutas del portal, roles autorizados en `meta.roles` y guard de navegación.
- `src/views/` — vistas de página; la vista de acceso denegado está en `AccessDeniedView.vue` y se
  expone en `/403`.
- `src/request/`, `src/auth/`, `src/delivery/` y `src/reports/` — módulos funcionales organizados
  con nombres en inglés.
- `src/components/` — componentes reutilizables; `src/services/` — comunicación con la API;
  `src/stores/` — estado compartido.
- `src/assets/` — estilos y recursos fuente. `dist/` es generado por Vite y no se edita a mano.

### Convenciones del portal

1. Vue Router contiene rutas de pantallas del portal, no endpoints Flask. Los endpoints `/api/...`
   se llaman desde los servicios del portal.
2. Cada ruta protegida declara `meta.roles` con los nombres exactos de rol devueltos por la API:
   `Jefe de Servicio`, `Servicio de Alimentacion` y `Sector Comedor`. Las rutas públicas (por
   ejemplo, login y `/403`) no requieren roles.
3. El guard del router mejora la navegación, pero no reemplaza los permisos que valida la API.
   El guard actual espera el usuario en `sessionStorage` bajo la clave `usuario`, con la forma
   devuelta por la API (`usuario.rol.nombre`). Al implementar o cambiar la sesión, actualizar esta
   convención junto con el guard.
4. Centralizar las solicitudes HTTP en `src/services/` (el cliente común previsto por el issue):
   leer `VITE_API_BASE_URL` del entorno, adjuntar Bearer token cuando corresponda y normalizar los
   errores de la API. No incluir URLs de API fijas ni credenciales en el código.
5. Las variables `VITE_*` son visibles para el navegador y no deben contener secretos. Documentar
   las variables del portal en `portal/.env.example`; no confundirlas con las variables de Flask.

### Reglas clave

1. **`create_app()`**: vive en `src/web/__init__.py`; todo registro nuevo (blueprint, extensión,
   context processor, comando CLI) va ahí o en su módulo correspondiente.
2. **Rutas protegidas**: casi todas las rutas web quedan protegidas por `before_request`
   `require_login`: solo lo listado en `PUBLIC_ENDPOINTS` es accesible sin sesión. Toda vista
   nueva debe asumir `g.current_user` no nulo.
3. **Permisos**: patrón `modulo_accion` (ej.: `pedido_index`, `usuario_bloquear`). Los permisos por
   rol se definen en `app/database/seeds.py` (`PERMISOS_POR_ROL`); el Administrador recibe todos.
   En vistas web se aplican con los decoradores de `app/utils/decorators.py`, que comparten la misma
   respuesta: **401** si no hay sesión (`g.current_user` nulo) y **403** si no corresponde el acceso.
   Elegir uno según el alcance:
   - `@permission_required("permiso")`: cualquier usuario **logueado con el permiso**, sin restricción
     de rol (ej.: vistas de `staff/`, índices de catálogos `tipo_menu_index` / `tipo_personal_index`).
   - `@admin_permission_required("permiso")`: solo usuarios con **rol "Administrador"** que además
     tengan el permiso (ej.: módulos `user/`, `sectors/`, `settings/`, altas/ediciones de catálogos).
   - `@jefe_permission_required("permiso")`: solo usuarios con **rol "Jefe de Servicio"**, con el
     permiso y con **sector asignado** (si no lo tiene, 403 con mensaje para pedirle al Administrador).
     Usado en todo el módulo `requests/` (ej.: `pedido_index`, `pedido_new`).
   En la API el equivalente es `@api_permission_required` (ver regla 4).
4. **API JSON** (prefijo `/api`):
   - Orden de decoradores: `@api_bp.get("/ruta")` → `@token_required` → `@api_permission_required("permiso")`.
   - Usuario en `g.current_user`; token en `g.api_token`.
   - Sus invariantes de seguridad (alcance por sector, formato de errores, CSRF, orden
     401 → 403 → reglas) están en **"Reglas no negociables"**, más abajo.
   - Al agregar un endpoint: documentarlo en `documents/api_docs/api.md`.
5. **Modelos**: un archivo por agregado en `app/database/models/`; importarlos todos en
   `__init__.py` para que Alembic vea el esquema completo. Tablas y campos en nombres en español
   (`__tablename__` explícito). Contraseñas **solo** como hash (`User.set_password`).
6. **Seeds**: `app/database/seeds.py` es el único lugar que crea datos iniciales y debe seguir
   siendo **idempotente** (usar `_get_or_create`). No hacer seed desde modelos ni controllers.
7. **Transacciones**: quien persiste decide cuándo commitear (ver docstring de `seeds.py`).
8. **Templates**: usar los componentes existentes en `templates/components/` (navbar, sidebar,
   paginations, messages) y macros (`macros/buttons.html`, `macros/input.html`). Las clases de
   Tailwind se generan desde `static/src/input.css`; no editar `static/dist/output.css` a mano.

### Reglas no negociables (invariantes de seguridad)

- **Alcance por sector**: el Jefe de Servicio solo accede a su sector, y el sector **siempre** sale
  de `sector_del_jefe()` (`app/utils/api/decorators.py`); jamás de un query param ni del body.
- **Nunca exponer datos sensibles**: la API no devuelve `password_hash` ni tokens en texto plano.
- **Errores de la API**: siempre con `api_error(codigo, mensaje, detalles=None)`
  (`app/utils/api/errors.py`), en el formato `{"error": {"codigo", "mensaje", "detalles?"}}`
  documentado en `documents/api_docs/api.md`.
- **Orden de evaluación**: 401 (sin sesión/token) → 403 (sin permiso) → reglas propias del
  endpoint; no invertirlo.
- **CSRF exento solo en `api_bp`**: todas las rutas web sí lo validan.

### Patrón MVC y buenas prácticas de programación

El proyecto sigue el patrón **Modelo–Vista–Controlador (MVC)** con persistencia tipo *Active
Record*. El módulo de usuarios es la referencia canónica del patrón; todo módulo nuevo debe
seguirlo:

| Capa | Referencia (módulo User) | Responsabilidad | NO debe hacer |
|---|---|---|---|
| **Modelo (M)** | `app/database/models/user.py` (`User`) | Tablas, columnas, relaciones y comportamiento propio de la entidad: persistencia (`create`, `save`, `delete`), búsquedas (`find_by_id`, `find_by_email`, `search`) e invariantes intrínsecos (`set_password`, `check_password`, `has_permission`, `associations`). | Reglas de negocio que cruzan entidades (unicidad de email/DNI, "último Administrador", sector obligatorio para el Jefe): esas van en el service. |
| **Vista (V)** | `src/web/templates/users/` + `app/forms/user/` (WTForms) | Presentar datos y capturar entrada con validación server-side (`UserCreateForm`, `UserUpdateForm`, `load_choices`). | Ejecutar consultas, transacciones ni reglas de negocio. |
| **Controlador (C)** | `app/controllers/user/` (`create.py`, `update.py`, `delete.py`, `block.py`, `index.py`, `show.py`) | Recibir la petición HTTP, aplicar el decorador de permiso, orquestar el service y decidir la respuesta (render, flash + redirect o `abort(404)`). | Replicar reglas de negocio ni escribir en la base por su cuenta (los escritos van por el service). |
| **Servicios** | `app/services/users/management.py` | Reglas de negocio y operaciones transaccionales (`crear_usuario`, `actualizar_usuario`, `aplicar_rol`, `bloquear`, `eliminar_usuario`), con errores de dominio propios (`ReglaError`). | Depender de `request`/`g`, usar `flash`/`render_template`/`jsonify` ni devolver respuestas HTTP. |

Reglas de separación de capas (tal como lo hace el módulo User):

- **Lecturas**: el controller puede consultar el modelo directamente con sus classmethods
  (`User.find_by_id(...)`, `User.search(...)`, `Role.all()`), siempre y cuando sea solo lectura y
  la query no contenga reglas de negocio.
- **Escrituras**: toda operación que modifique estado pasa por un service. El controller llama a la
  función del service; el service valida/regla y delega la persistencia en el modelo
  (`User.create`, `user.save`, `user.delete`).
- **Errores de dominio**: los services lanzan `ReglaError(mensaje, campo=None)`. El controller la
  captura y decide la presentación: si tiene `campo`, agrega el mensaje al error de ese campo del
  formulario (`getattr(form, e.campo).errors.append(str(e))`); si no, `flash(str(e), "error")`.
  Un `except Exception` genérico con mensaje "Error interno." protege el resto.
- **Flujo de escritura web (PRG)**: `form.validate_on_submit()` → `try` service → `except
  ReglaError` → `else: flash(..., "success"); redirect(url_for(...))` (Post/Redirect/Get). En
  acciones sin formulario (p. ej. `block.py`, `delete.py`): `User.find_by_id(...)` → `abort(404)`
  si no existe → `try` service → `flash` + `redirect`.
- **Orden de decoradores**: primero el de ruta (`@user_bp.route(...)`/`@user_bp.post(...)`), luego
  el de permiso. En el módulo User corresponde `@admin_permission_required("usuario_new")` porque sus
  vistas son exclusivas del Administrador; en otros módulos usar el decorador que indique el alcance
  de la regla 3 (`permission_required` o `jefe_permission_required`).
- **Un controller por acción**: un archivo por vista o grupo coherente (`user/create.py`,
  `user/update.py`, `user/delete.py`, `user/block.py`); funciones pequeñas con una sola
  responsabilidad y helpers privados con `_` para parsear entradas (`_parse_filters`).
- **Services**: argumentos **keyword-only** después de los datos base (`def crear_usuario(*, email,
  nombre, ...)`), normalización (`strip().lower()`) antes de validar y validación completa antes
  de mutar ningún objeto; separar helpers privados (`_sector_para_rol`) y constantes de dominio
  (`ROL_ADMIN`) arriba del módulo.
- **Sin lógica duplicada entre capas**: la lógica compartida por web y API vive en `app/services/`,
  no copiada en ambos controllers.
- **Imports**: los models y services no deben importar controllers ni templates (evita ciclos y
  mantiene el sentido de dependencia MVC).

### Docstrings y documentación de código

- **Todo módulo, función, método, clase y decorador nuevo o modificado debe llevar docstring**,
  escrita en español, en estilo reST (secciones `Args`, `Returns`, `Raises`) compatible con
  Sphinx/napoleon.
- Formato recomendado para funciones y métodos con parámetros no trivial (siguiendo el estilo de
  `app/services/users/management.py`):

  ```python
  def crear_usuario(*, email, nombre, apellido, dni, password,
                    rol_id, sector_id, activo) -> User:
      """Crea un usuario aplicando las reglas de negocio.

      Normaliza los datos, verifica que el email y el DNI no estén en uso y
      que el rol y el sector sean válidos. Lanza ``ReglaError`` si alguna
      regla no se cumple.

      Args:
          email: Correo electrónico (se normaliza a minúsculas).
          nombre: Nombre del usuario.
          apellido: Apellido del usuario.
          dni: Documento nacional de identidad.
          password: Contraseña en texto plano (se guarda hasheada).
          rol_id: Identificador del rol a asignar.
          sector_id: Identificador del sector, si el rol lo requiere.
          activo: Indica si la cuenta arranca activa.

      Returns:
          El ``User`` recién creado y confirmado en la base.

      Raises:
          ReglaError: Si el email o el DNI ya están en uso, o el rol/sector
              no cumplen las reglas de negocio.
      """
  ```

- Los **docstrings de clases** describen la entidad o el componente y su propósito de negocio
  (p. ej. `"""Representa una solicitud de comida de un usuario."""`).
- Los **decoradores** (`@permission_required`, `@token_required`, etc.) deben documentar tanto el
  comportamiento que agregan como el contenido que dejan en `g`.
- Comentarios en línea solo para aclarar *por qué*, no *qué*; el *qué* lo expone el docstring.
- Al modificar una función existente sin docstring, aprovechar el cambio para agregarla.

## 5. Configuración y variables de entorno

`.env.example` en la raíz define las variables esperadas:

| Variable | Obligatoria | Descripción |
|---|---|---|
| `SECRET_KEY` | Sí | `create_app()` **falla** si no está definida. |
| `DATABASE_URL` | Sí | Ej.: `postgresql+psycopg2://user:pass@localhost:5432/hospital`. `create_app()` falla si no está. En PowerShell: `$env:DATABASE_URL = "..."` (solo vive en esa sesión). |
| `API_TOKEN_TTL_HOURS` | No (def. `8`) | Horas de vigencia de los tokens Bearer.Debe ser número positivo; si no, la app no arranca. |
| `API_CORS_ORIGINS` | No (def. `http://localhost:5173`) | Orígenes CORS separados por coma. Vacía deshabilita CORS. **No admite `*`**: si se define, la app no arranca. |
| `SESSION_COOKIE_SECURE` | No | `true` solo en producción con HTTPS. |

Notas importantes:
- El `.env` de la raíz **no está conectado automáticamente** al arranque: `create_app()` lee
  `os.environ` directamente. En la práctica las variables se definen en la terminal (ver README de
  `admin/`). `app/config.py` tiene un `load_dotenv()` hacia `admin/.env`, pero ese módulo hoy no es
  importado por la factory; si vas a usarlo, unificar primero el origen de configuración.
- `.env` está en `.gitignore`: **nunca** commitear credenciales. Si se agrega una variable nueva,
  actualizar `.env.example` y `documents/api_docs/api.md` (si afecta a la API).
- Credenciales seed del admin inicial (solo para desarrollo): `admin@hospital-ludovica.gob.ar` /
  `CambiarInmediatamente123`. Nunca usarlas en un deploy real.

## 6. Git y flujo de trabajo

- Remoto: GitLab de la cátedra (`gitlab.catedras.linti.unlp.edu.ar`, grupo `grupo17`).
- Flujo: ramas `feature/*` (o `feat/*`) se crean desde `development` y se mergean vía Merge Request
  hacia `development`. `main` es rama estable. **No commitear directo en `development` ni `main`.**
- Commits: estilo Conventional Commits, frecuentemente con el archivo/scope en el mensaje, en
  español. Ejemplos reales del historial:
  - `feat(auth.py, api_decorators.py), agrego decoradores`
  - `fix: Refactoring del init de web`
- No commitear: `.env`, `flask_session/` ni `static/dist/`.

## 7. Guía para resolver problemas con IA

Cuando se pida arreglar un bug o investigar un comportamiento, seguir este orden:

1. **Reproducir primero**: reproducir el problema con un caso concreto (una request HTTP, un
   comando o un dato de entrada) antes de suponer; una reproducción que falla describe el
   problema mejor que cualquier hipótesis.
2. **Leer la especificación antes que el código**: para dudas de comportamiento de la API, la fuente
   de verdad es `documents/api_docs/api.md`; para reglas de negocio, `documents/proposito_del_proyecto.md`.
3. **Rastrear la petición completa**: ruta (blueprint en `app/controllers/`) → permiso
   (`app/utils/decorators.py` / `app/utils/api/decorators.py` + `seeds.py`) → service (`app/services/`) → modelo
   (`app/database/models/`). Muchos "bugs" son permisos mal asignados en seeds o un decorador
   olvidado.
4. **Errores de arranque / configuración**: casi siempre son `SECRET_KEY`, `DATABASE_URL`,
   `API_TOKEN_TTL_HOURS` inválida o `API_CORS_ORIGINS` con `*` (§5). Los mensajes de `create_app()`
   lo indican explícitamente.
5. **Errores de esquema**: si el código y la base divergen, revisar `migrations/versions/`; no
   hacer `db.create_all()` sobre una base con datos ni editar migraciones ya aplicadas: crear una
   nueva.
6. **Verificación obligatoria**: al final de cada tarea completar el checklist del Definition of
   Done (§10).

## 8. Restricciones y avisos para IAs

- Escribir comentarios, nombres de variables, mensajes al usuario y docstrings **en español**
  (consistente con el resto del repo). Todo módulo, función, método, clase o decorador nuevo o
  modificado **debe** llevar docstring (ver §4, "Docstrings y documentación de código").
- Respetar el patrón MVC (ver §4, "Patrón MVC y buenas prácticas de programación"): no mezclar
  lógica de negocio en controllers ni en models, y no poner queries ni transacciones en templates.
- `calculadora_ACT_1/` y los archivos de sesión/cache no son parte del producto: ignorarlos.
- Si un cambio de esquema afecta modelos usados por seeds, actualizarlos en el mismo commit.

## 9. Límites de autonomía: preguntar antes de...

Estas acciones **no se ejecutan por iniciativa propia**. Si la tarea las requiere, pausar y
consultar al usuario explicando qué se quiere hacer y por qué:

- **Esquema de base de datos**: crear migraciones destructivas (borrar o renombrar columnas/tablas,
  cambiar tipos), editar migraciones ya aplicadas, o correr `init-db` / `db.drop_all()` sobre una
  base con datos (ver §7, punto 5).
- **Permisos y seguridad**: modificar `PERMISOS_POR_ROL` en `seeds.py`, agregar, quitar o renombrar
  permisos, o cambiar los decoradores de permiso y el alcance por sector (§4: reglas 3 y 4 y
  "Reglas no negociables").
- **Dependencias**: instalar o actualizar paquetes (`pyproject.toml` de Poetry o `package.json` de
  npm) sin pedido explícito.
- **Git**: trabajar o commitear directo en `main` o `development`, force-push, rebase/squash o
  borrado de ramas (propias o ajenas), y commitear los artefactos de §6.
- **Trabajo existente**: borrar o sobrescribir archivos con cambios sin commitear del usuario, sin
  consultar antes.
- **Alcance**: refactor transversal no pedido (renombrar módulos, mover archivos, reformateo en
  masa) que exceda lo que se pidió.

Lo que sí se espera sin preguntar es completar el Definition of Done (§10).

## 10. Definition of Done (checklist de cierre)

Una tarea está terminada solo cuando los puntos **aplicables** están cumplidos:

- [ ] Si se tocó la API (endpoints, permisos, respuestas): `documents/api_docs/api.md` refleja el
      comportamiento nuevo.
- [ ] Todo módulo, función, método, clase o decorador nuevo o modificado tiene docstring en
      español (§4, "Docstrings y documentación de código").
- [ ] Si cambió el esquema: existe una migración **nueva** en `migrations/versions/` y fue
      aplicada (nunca editar las ya aplicadas; ver §7, punto 5).
- [ ] Si se agregó una variable de entorno: `.env.example` actualizado (y
      `documents/api_docs/api.md` si afecta a la API).
- [ ] Nada queda pendiente de la lista "preguntar antes de..." (§9).
