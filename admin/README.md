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


## Ejecución
Paso 1. Pararte dentro de la carpeta 'admin'

Paso 2. ejecutar el siguiente comando 'poetry run flask --app web run'

Nota: Si se quiere ejecutar la aplicacion el modo debug, se debe ejecutar este comando
    'poetry run flask --app web:create_app --debug run'