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
│   ├── package.json
│   ├── package-lock.json
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── extensions.py
│   │   ├── controllers/
│   │   │   ├── __init__.py
│   │   │   ├── auth/
│   │   │   │   ├── __init__.py
│   │   │   │   └── login.py
│   │   │   ├── menu_types.py
│   │   │   ├── staff_types.py
│   │   │   └── user/
│   │   │       ├── __init__.py
│   │   │       ├── block.py
│   │   │       └── index.py
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   ├── seeds.py
│   │   │   └── models/
│   │   │       ├── __init__.py
│   │   │       ├── access_token.py
│   │   │       ├── authorization.py
│   │   │       ├── catalogues.py
│   │   │       ├── configuration.py
│   │   │       ├── delivery.py
│   │   │       ├── history.py
│   │   │       ├── permission.py
│   │   │       ├── quota.py
│   │   │       ├── request.py
│   │   │       ├── role.py
│   │   │       ├── sector.py
│   │   │       ├── staff.py
│   │   │       └── user.py
│   │   ├── forms/
│   │   │   ├── __init__.py
│   │   │   ├── catalogs.py
│   │   │   ├── settings.py
│   │   │   └── auth/
│   │   │       ├── __init__.py
│   │   │       └── login.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── audit.py
│   │   │   ├── catalogs.py
│   │   │   ├── settings.py
│   │   │   └── user_admin.py
│   │   └── utils/
│   │       ├── __init__.py
│   │       ├── decorators.py
│   │       └── paginations.py
│   ├── src/
│   │   └── web/
│   │       ├── __init__.py
│   │       ├── handler/
│   │       │   └── errores.py
│   │       └── templates/
│   │           ├── error.html
│   │           ├── home.html
│   │           ├── layout.html
│   │           ├── login.html
│   │           ├── maintenance.html
│   │           ├── profile.html
│   │           ├── components/
│   │           │   ├── messages.html
│   │           │   ├── navbar.html
│   │           │   ├── paginations.html
│   │           │   └── sidebar.html
│   │           ├── menu_types/
│   │           │   ├── edit.html
│   │           │   ├── index.html
│   │           │   └── new.html
│   │           ├── sectors/
│   │           │   └── index.html
│   │           ├── settings/
│   │           │   └── index.html
│   │           ├── staff/
│   │           │   └── index.html
│   │           ├── staff_types/
│   │           │   ├── edit.html
│   │           │   ├── index.html
│   │           │   └── new.html
│   │           └── users/
│   │               └── index.html
│   ├── static/
│   │   ├── style.css
│   │   ├── src/
│   │   │   └── input.css
│   │   └── dist/
│   │       └── output.css
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── constantes.py
│       ├── test_bloqueo.py
│       ├── test_catalogs.py
│       ├── test_constraints.py
│       ├── test_listados_paginacion.py
│       ├── test_login_form.py
│       ├── test_maintenance_pagination.py
│       ├── test_models_smoke.py
│       ├── test_pedidos_tres_estados.py
│       ├── test_permisos.py
│       ├── test_sesion.py
│       ├── test_settings_screen.py
│       └── test_settings_service.py
```

## 2. Gestión de dependencias

`admin/pyproject.toml`: proyecto `web` v0.1.0, Python `>=3.14`. Dependencias: `flask`, `flask-sqlalchemy`, `psycopg2-binary`, `flask-session`, `flask-migrate`, `python-dotenv`. Grupo `test`: `pytest`. Paquetes declarados: `{include = "web", from = "src"}` y `{include = "app"}`.