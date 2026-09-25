# Estructura del proyecto

> Relevamiento de lo que existe actualmente en el proyecto.


## 1. Árbol del proyecto

```text
code/
├── .env.example
├── .gitignore
├── README.md
├── documents/
│   ├── estructura_del_proyecto.md
│   └── proposito_del_proyecto.md
└── admin/
    ├── README.md
    ├── pyproject.toml
    ├── poetry.lock
    ├── app/
    │   ├── __init__.py
    │   ├── config.py
    │   ├── controllers/
    │   │   └── __init__.py
    │   ├── database/
    │   │   ├── __init__.py
    │   │   └── models/
    │   │       ├── __init__.py
    │   │       ├── base.py
    │   │       ├── circuito.py
    │   │       ├── auditoria.py
    │   │       └── stubs.py
    │   └── forms/
    │       └── __init__.py
    ├── src/
    │   └── web/
    │       ├── __init__.py          (create_app + rutas + handlers de error)
    │       ├── extensions.py        (db, migrate)
    │       ├── handler/
    │       │   └── errores.py
    │       └── templates/
    │           ├── layout.html
    │           ├── home.html
    │           └── error.html
    ├── static/
    │   └── style.css
    └── tests/
        ├── __init__.py
        └── test_models_smoke.py
```

## 2. Gestión de dependencias

`admin/pyproject.toml`: proyecto `web` v0.1.0, Python `>=3.14`. Dependencias: `flask`, `flask-sqlalchemy`, `psycopg2-binary`, `flask-session`, `flask-migrate`, `python-dotenv`. Grupo `test`: `pytest`. Paquetes declarados: `{include = "web", from = "src"}` y `{include = "app"}`.