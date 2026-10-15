# AGENTS.md — Guía para asistentes de IA

> Archivo de referencia para IAs (OpenCode, Copilot, Cursor, Claude Code, etc.) que trabajen
> sobre este repositorio. Léelo completo antes de modificar código. Si algo de este documento
> deja de ser cierto, actualízalo junto con el cambio.

## 1. Qué es el proyecto

Repositorio del **Grupo 17** (Proyecto 2026, LINTI - UNLP). Aplicación web para digitalizar el
circuito de solicitud, autorización y entrega de comidas del Servicio de Alimentación y
Dietética del Hospital "Sor María Ludovica".

Documentación de negocio (leer antes de tocar lógica):
- `documents/proposito_del_proyecto.md` — objetivos, roles y reglas del dominio.
- `documents/api.md` — especificación de la API JSON (fuente de verdad de la API).
- `documents/estructura_del_proyecto.md` — relevamiento de estructura (puede estar desactualizado respecto al código; el código manda).

### Componentes

| Carpeta | Qué es |
|---|---|
| `admin/` | **La app principal.** Flask + SQLAlchemy. Incluye la aplicación privada del Administrador y la API JSON para los roles operativos. |
| `documents/` | Documentación del proyecto en Markdown. |
| `calculadora_ACT_1/` | Actividad 1 de la cátedra (calculadora CLI). No forma parte de la app; no modificar salvo pedido explícito. |
| `flask_session/`, `__pycache__/` | Artefactos ignorados por git. No editar ni commitear. |

## 2. Stack tecnológico

- **Python >= 3.14** (instalado en la máquina: 3.14.4), gestionado con **Poetry 2.x**.
- **Flask 3** con `flask-sqlalchemy`, `flask-migrate` (Alembic), `flask-session` (sesiones en filesystem),
  `flask-wtf`/`wtforms` (formularios + CSRF), `psycopg2-binary` (PostgreSQL), `python-dotenv`, `bcrypt`.
- **Base de datos**: PostgreSQL en desarrollo (las pruebas usan SQLite en memoria).
- **Frontend**: Jinja2 + Tailwind CSS 4 (CLI) + Flowbite. Node.js solo se usa para compilar CSS.
- **Pruebas**: `pytest`.

## 3. Comandos esenciales

Todos los comandos de Python se ejecutan **desde la carpeta `admin/`**:

```bash
cd admin

# Instalar dependencias de desarrollo y pruebas (una vez por clone)
poetry install --with test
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

# Pruebas
poetry run pytest                                 # todas
poetry run pytest tests/api/test_api_acceso.py    # un archivo
poetry run pytest -k "login"                      # por nombre
```

En cada `create_app()`, la aplicación aplica las migraciones pendientes (o completa
una base previa creada con `init-db`) y ejecuta `run_seeds()`. Esto incluye los
datos demo y el Administrador inicial cuando todavía no existe; el usuario de base
de datos necesita permisos de escritura y de modificación del esquema.

Las pruebas **no necesitan PostgreSQL** ni configuración previa: `tests/conftest.py` arma una app
por test con `DATABASE_URL=sqlite://`, CSRF desactivado y sesiones en un tmpdir.
Para despliegues, instalar solo dependencias de la aplicación con `poetry install --only main`;
el grupo opcional `test` (incluido `pytest`) no se instala ni se ejecuta.

## 4. Arquitectura y convenciones

### Estructura de `admin/`

```
admin/
├── app/                      # lógica de la aplicación
│   ├── __init__.py
│   ├── config.py             # Config (ver §5, nota sobre su uso)
│   ├── extensions.py         # instancias de db, migrate, csrf, session (evitar imports circulares)
│   ├── controllers/          # blueprints (HTTP), un paquete por módulo
│   │   ├── api/              # API JSON (api_bp, prefijo /api): auth, requests, authorizations,
│   │   │                     # authorized_meals, deliveries, quotas, personnel, summaries, general
│   │   ├── auth/ home/ profile/ sectors/ settings/ staff/ user/
│   │   ├── catalogs/         # menu_types.py, staff_types.py
│   │   └── requests.py       # requests_bp (prefijo /pedidos)
│   ├── services/             # lógica de negocio, un paquete por módulo
│   │   ├── api/              # api_token, requests, authorizations, deliveries, quotas, personnel, ...
│   │   ├── catalogs/ sectors/ settings/ staff/ users/
│   │   └── audit.py summaries.py
│   ├── forms/                # WTForms (validación server-side): auth/ user/ staff/ catalogs/ settings/
│   ├── database/
│   │   ├── models/           # SQLAlchemy (un archivo por agregado)
│   │   └── seeds.py          # datos iniciales, idempotente
│   └── utils/
│       ├── decorators.py     # @permission_required (vistas web), paginations.py
│       └── api/              # decorators.py (token_required, api_permission_required, sector_del_jefe),
│                             # errors.py (api_error), cors.py, validators/ (por endpoint)
├── src/web/                  # entrypoint Flask
│   ├── __init__.py           # create_app() — application factory
│   ├── handler/errores.py    # manejadores de error
│   └── templates/            # Jinja2 (components/, macros/, un dir. por módulo)
├── static/
│   ├── src/input.css         # fuente de Tailwind (no editar dist a mano)
│   ├── dist/                 # output.css + flowbite.min.js (generado, gitignored)
│   └── js/                   # JS de páginas (user/)
├── migrations/versions/      # Alembic
└── tests/                    # pytest (ver §6): archivos sueltos + subcarpetas por módulo
```

### Reglas clave

1. **Application factory**: `create_app()` vive en `src/web/__init__.py`. Todo registro nuevo
   (blueprint, extensión, context processor, comando CLI) va ahí o en su módulo correspondiente.
2. **Blueprints**: las vistas web nuevas se definen como blueprint y se registran en `create_app()`.
   Casi todas las rutas web quedan protegidas por `before_request` `require_login`: solo lo listado
   en `PUBLIC_ENDPOINTS` es accesible sin sesión. Toda vista nueva debe asumir `g.current_user` no nulo.
3. **Permisos**: patrón `modulo_accion` (ej.: `pedido_index`, `usuario_bloquear`). En vistas web se
   aplica con `@permission_required("permiso")` (`app/utils/decorators.py`). Los permisos por rol se
   definen en `app/database/seeds.py` (`PERMISOS_POR_ROL`); el Administrador recibe todos.
4. **API JSON** (prefijo `/api`):
   - Orden de decoradores: `@api_bp.get("/ruta")` → `@token_required` → `@api_permission_required("permiso")`.
   - Usuario en `g.current_user`; token en `g.api_token`.
   - El alcance por sector del Jefe de Servicio **siempre** sale de `sector_del_jefe()`, nunca de un
     parámetro del cliente.
   - Errores solo con `api_error(codigo, mensaje, detalles=None)` (`app/utils/api/errors.py`) para
     mantener el formato `{"error": {"codigo", "mensaje", "detalles?"}}` documentado en `documents/api.md`.
   - CSRF está exento en `api_bp`; las rutas web sí lo usan.
   - Al agregar un endpoint: documentarlo en `documents/api.md` y sumar tests (§6).
5. **Modelos**: un archivo por agregado en `app/database/models/`; importarlos todos en
   `__init__.py` para que Alembic vea el esquema completo. Tablas y campos en nombres en español
   (`__tablename__` explícito). Contraseñas **solo** como hash (`User.set_password`).
6. **Seeds**: `app/database/seeds.py` es el único lugar que crea datos iniciales y debe seguir
   siendo **idempotente** (usar `_get_or_create`). No hacer seed desde modelos ni controllers.
7. **Transacciones**: quien persiste decide cuándo commitear (ver docstring de `seeds.py`).
8. **Templates**: usar los componentes existentes en `templates/components/` (navbar, sidebar,
   paginations, messages) y macros (`macros/buttons.html`, `macros/input.html`). Las clases de
   Tailwind se generan desde `static/src/input.css`; no editar `static/dist/output.css` a mano.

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
  actualizar `.env.example` y `documents/api.md` (si afecta a la API).
- Credenciales seed del admin inicial (solo para desarrollo): `admin@hospital-ludovica.gob.ar` /
  `CambiarInmediatamente123`. Nunca usarlas en un deploy real.

## 6. Pruebas

- Ubicación: `admin/tests/`. Organización mixta: archivos sueltos por tema
  (`test_catalogs.py`, `test_constraints.py`, `test_listados_paginacion.py`, `test_models_smoke.py`)
  y subcarpetas por módulo (`api/`, `login/`, `permissions/`, `quotas/`, `requests/`, `sectors/`,
  `settings/`, `users/`; `meals/` y `staff/` existen pero están vacías).
  Los tests de la API están en `tests/api/test_api_acceso.py` (quién puede acceder) y
  `tests/api/test_api_endpoints.py` (qué devuelven).
- Convención: nombres de test en español describiendo el comportamiento
  (ej.: `test_un_usuario_bloqueado_no_puede_iniciar_sesion`).
- Fixtures compartidos en `tests/conftest.py`: `flask_app`, `client`, `make_user`, `login`, `email_de`.
- Helpers de API en `tests/api/api_helpers.py`: `api_auth("Sector Comedor")` crea el usuario, hace login
  y devuelve el header `Authorization`; también `bearer()`, `obtener_token()`, `assert_error()`, etc.
- Constantes compartidas en `tests/constantes.py` (`PASSWORD`, credenciales admin).
- **Al cambiar comportamiento existente, correr la suite completa** (`poetry run pytest`) antes de
  dar el trabajo por terminado. Al agregar un endpoint o permiso, sumar tests en el archivo
  correspondiente.

## 7. Git y flujo de trabajo

- Remoto: GitLab de la cátedra (`gitlab.catedras.linti.unlp.edu.ar`, grupo `grupo17`).
- Flujo: ramas `feature/*` (o `feat/*`) se crean desde `development` y se mergean vía Merge Request
  hacia `development`. `main` es rama estable. **No commitear directo en `development` ni `main`.**
- Commits: estilo Conventional Commits, frecuentemente con el archivo/scope en el mensaje, en
  español. Ejemplos reales del historial:
  - `feat(auth.py, api_decorators.py), agrego decoradores`
  - `fix: Refactoring del init de web`
  - `docs(api.md) cambio la pruebas para la api base`
- No commitear: `.env`, `flask_session/`, `__pycache__/`, `node_modules/`, `static/dist/` (todo ya
  está en `.gitignore`).

## 8. Guía para resolver problemas con IA

Cuando se pida arreglar un bug o investigar un comportamiento, seguir este orden:

1. **Reproducir primero**: escribir o reproducir un test que falle describe el problema mejor que
   cualquier suposición. Para HTTP, usar `client` + `api_auth`/`login`; para lógica de servicios,
   un test directo sobre el service.
2. **Leer la especificación antes que el código**: para dudas de comportamiento de la API, la fuente
   de verdad es `documents/api.md`; para reglas de negocio, `documents/proposito_del_proyecto.md`.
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
6. **Verificación obligatoria**: al final de cada tarea correr `poetry run pytest` (desde `admin/`)
   y confirmar 0 fallos. Si el cambio tocó la API, verificar también que `documents/api.md` refleje
   el comportamiento nuevo.

## 9. Restricciones y avisos para IAs

- Escribir comentarios, nombres de variables, mensajes al usuario y docstrings **en español**
  (consistente con el resto del repo).
- No subir niveles de exposición de datos: la API nunca debe devolver `password_hash` ni tokens en
  texto plano (ver `tests/users/test_user_password_privacy.py`).
- No romper el formato de error JSON de la API ni el orden de evaluación 401 → 403 → reglas del
  endpoint.
- El alcance por sector (Jefe de Servicio) es un invariante de seguridad: jamás tomar `sector_id`
  de un query param o body del cliente.
- `calculadora_ACT_1/` y los archivos de sesión/cache no son parte del producto: ignorarlos.
- Si un cambio de esquema afecta modelos usados por seeds o tests, actualizar ambos en el mismo
  commit.
