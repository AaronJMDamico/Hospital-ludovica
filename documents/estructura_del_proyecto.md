# Estructura del proyecto

> Relevamiento de lo que existe actualmente en el proyecto.


## 1. Árbol del proyecto

```text
code/
├── .env
├── .env.example
├── .gitignore
├── README.md
├── documents/
│   ├── estructura_del_proyecto.md
│   └── proposito_del_proyecto.md
├── admin/
│   ├── README.md
│   ├── pyproject.toml
│   ├── poetry.lock
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── controllers/
│   │   │   └── __init__.py
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   ├── extensions.py
│   │   │   ├── seed.py
│   │   │   └── models/
│   │   │       ├── __init__.py
│   │   │       ├── auditoria.py
│   │   │       ├── base.py
│   │   │       ├── circuito.py
│   │   │       └── stubs.py
│   │   ├── forms/
│   │   │   └── __init__.py
│   │   └── services/
│   │       ├── __init__.py
│   │       └── auditoria.py
│   ├── src/
│   │   └── web/
│   │       ├── __init__.py
│   │       ├── handler/
│   │       │   └── errores.py
│   │       └── templates/
│   │           ├── error.html
│   │           ├── home.html
│   │           └── layout.html
│   ├── static/
│   │   └── style.css
│   └── tests/
│       ├── __init__.py
│       ├── test_constraints.py
│       └── test_models_smoke.py
└── calculadora_ACT_1/
    ├── calculadora.py
    ├── division.py
    ├── multiplicar.py
    ├── resta.py
    ├── suma.py
    └── validar_datos.py
```

## 2. Gestión de dependencias

`admin/pyproject.toml`: proyecto `web` v0.1.0, Python `>=3.14`. Dependencias: `flask`, `flask-sqlalchemy`, `psycopg2-binary`, `flask-session`, `flask-migrate`, `python-dotenv`. Grupo `test`: `pytest`. Paquetes declarados: `{include = "web", from = "src"}` y `{include = "app"}`.