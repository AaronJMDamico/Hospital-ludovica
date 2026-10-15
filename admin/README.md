# Admin

Actividad 2, primera app con poetry.


## Instalación
Paso 1. Primero instalar poetry con "pip install poetry" en su python o en el entorno virtual en el que esten.

Paso 2. Para desarrollo y pruebas, desde la carpeta `admin`, ejecutar `poetry install --with test`.
Esto instala las dependencias de la aplicación y el grupo opcional de pruebas.

Paso 3. Para activar el entorno virtual de poetry: `poetry shell` (o `poetry env activate` según la versión).
    Este paso es solo necesario si no tenés un entorno virtual propio activado de antemano. Si poetry detecta 
    que ya estás dentro de un entorno virtual, no va a crear uno nuevo y va a instalar las dependencias ahí directamente.

Nota: Si van a agregar dependencias en poetry lo tienen que hacer con este comando "poetry add nombre de la dependencia"
de esa manera se actualizan solos los archivos mencionados en el paso 2

## Base de datos PostgreSQL
1. Crear la base `hospital` en PostgreSQL (por ejemplo, desde DataGrip).

2. Desde PowerShell, en la misma terminal donde se ejecutaran los comandos Flask, definir la URL:

    ```powershell
    $env:DATABASE_URL = "postgresql+psycopg2://USUARIO:CONTRASEÑA@localhost:5432/hospital"
    ```

    Reemplazar `USUARIO` y `CONTRASENA` por las credenciales locales. Codificar como URL los caracteres especiales de la contraseña.

3. Crear las tablas y cargar los datos iniciales:

    ```powershell
    poetry run flask --app web:create_app init-db
    poetry run flask --app web:create_app seed
    ```

La variable `DATABASE_URL` solo permanece definida en esa sesión de PowerShell.

## Ejecución

### Desarrollo

```bash
# 1. Instalar dependencias de Python para desarrollo y pruebas
poetry install --with test

# 2. Instalar dependencias de Node.js
npm install

# 3. Compilar CSS en modo watch (recompila automáticamente al guardar)
npm run watch:css

# 4. Ejecutar Flask en modo debug (en otra terminal)
poetry run flask --app web:create_app:create_app --debug run
```

### Producción

```bash
# 1. Instalar dependencias
poetry install --only main
npm install

# 2. Compilar CSS minificado
npm run build:css

# 3. Ejecutar Flask (la factory prepara el esquema y carga el seed automáticamente)
poetry run flask --app web run
```

Al crear la aplicación, se aplican las migraciones pendientes y se ejecuta el seed
idempotente. En una base previa inicializada con `init-db`, se completan las tablas
faltantes y se registra el esquema actual antes del seed. Por eso, la instancia que
ejecuta la aplicación necesita permisos para modificar el esquema.

El seed completo también carga datos de demostración y crea el usuario Administrador
inicial si no existe. Cambiá la contraseña inicial inmediatamente después del primer
acceso y no uses esos datos de demostración en un entorno con información real.

El grupo de dependencias de pruebas es opcional, por lo que la instalación estándar de producción
no instala `pytest` ni las dependencias exclusivas de tests. Para desarrollo y ejecución local de
pruebas, instalarlo explícitamente con `poetry install --with test`.