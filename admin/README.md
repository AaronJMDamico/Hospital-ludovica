# Admin

Actividad 2, primera app con poetry.


## Instalación
Paso 1. Primero instalar poetry con "pip install poetry" en su python o en el entorno virtual en el que esten.

Paso 2. Cuando se traigan los cambios, ejecuten el comando "poetry install" parados dentro de la carpeta "admin"
eso instalará las dependencias que esten subidas en los archivos "pyproject.toml" y "poetry.lock"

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
Paso 1. Pararte dentro de la carpeta 'admin'

Paso 2. ejecutar el siguiente comando 'poetry run flask --app web:create_app run'

Nota: Si se quiere ejecutar la aplicacion el modo debug, se debe ejecutar este comando
    'poetry run flask --app web:create_app --debug run'