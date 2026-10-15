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
│   ├── api.md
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
│   │   │   ├── api/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── auth.py
│   │   │   │   └── general.py
│   │   │   ├── auth/
│   │   │   │   ├── __init__.py
│   │   │   │   └── login.py
│   │   │   ├── home.py
│   │   │   ├── menu_types.py
│   │   │   ├── sectors.py
│   │   │   ├── staff/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── create.py
│   │   │   │   ├── download_csv_template.py
│   │   │   │   ├── import_csv.py
│   │   │   │   └── index.py
│   │   │   ├── staff_types.py
│   │   │   └── user/
│   │   │       ├── __init__.py
│   │   │       ├── block.py
│   │   │       ├── create.py
│   │   │       ├── delate.py
│   │   │       ├── index.py
│   │   │       ├── show.py
│   │   │       └── update.py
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
│   │   │   ├── staff_filters.py
│   │   │   ├── staff_form.py
│   │   │   ├── auth/
│   │   │   │   ├── __init__.py
│   │   │   │   └── login.py
│   │   │   └── user/
│   │   │       ├── __init__.py
│   │   │       ├── create.py
│   │   │       └── update.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── api_token.py
│   │   │   ├── audit.py
│   │   │   ├── catalogs.py
│   │   │   ├── helpers.py
│   │   │   ├── settings.py
│   │   │   ├── site_settings.py
│   │   │   ├── staff_listing.py
│   │   │   ├── staff_service.py
│   │   │   └── user_admin.py
│   │   └── utils/
│   │       ├── __init__.py
│   │       ├── api_cors.py
│   │       ├── api_decorators.py
│   │       ├── api_errors.py
│   │       ├── api_validators.py
│   │       ├── decorators.py
│   │       └── paginations.py
│   ├── migrations/
│   │   ├── README
│   │   ├── alembic.ini
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 94fb250f1c74_modelo_inicial.py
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
│   │           ├── macros/
│   │           │   ├── buttons.html
│   │           │   └── input.html
│   │           ├── menu_types/
│   │           │   ├── edit.html
│   │           │   ├── index.html
│   │           │   └── new.html
│   │           ├── sectors/
│   │           │   └── index.html
│   │           ├── settings/
│   │           │   └── index.html
│   │           ├── staff/
│   │           │   ├── create.html
│   │           │   ├── import.html
│   │           │   └── index.html
│   │           ├── staff_types/
│   │           │   ├── edit.html
│   │           │   ├── index.html
│   │           │   └── new.html
│   │           └── users/
│   │               ├── create.html
│   │               ├── index.html
│   │               ├── show.html
│   │               └── update.html
│   ├── static/
│   │   ├── style.css
│   │   ├── js/
│   │   │   └── user_form.js
│   │   ├── src/
│   │   │   └── input.css
│   │   └── dist/
│   │       └── output.css
│   └── tests/
│       ├── __init__.py
│       ├── api_helpers.py
│       ├── conftest.py
│       ├── constantes.py
│       ├── login/
│       │   ├── test_login_form.py
│       │   └── test_sesion.py
│       ├── users/
│       │   ├── test_bloqueo.py
│       │   ├── test_user_delete.py
│       │   ├── test_user_form_validation.py
│       │   ├── test_user_password_privacy.py
│       │   ├── test_user_search.py
│       │   ├── test_user_show.py
│       │   └── test_user_status.py
│       ├── test_api_acceso.py
│       ├── test_api_endpoints.py
│       ├── test_catalogs.py
│       ├── test_constraints.py
│       ├── test_listados_paginacion.py
│       ├── test_maintenance_pagination.py
│       ├── test_models_smoke.py
│       ├── test_pedidos_tres_estados.py
│       ├── test_permisos.py
│       ├── test_settings_screen.py
│       └── test_settings_service.py
```

## 2. Gestión de dependencias

`admin/pyproject.toml`: proyecto `web` v0.1.0, Python `>=3.14`. Dependencias: `flask`, `flask-sqlalchemy`, `psycopg2-binary`, `flask-session`, `flask-migrate`, `python-dotenv`. Grupo `test`: `pytest`. Paquetes declarados: `{include = "web", from = "src"}` y `{include = "app"}`.