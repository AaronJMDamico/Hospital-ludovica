# Estructura del proyecto

> Relevamiento de lo que existe actualmente en el proyecto.


## 1. Árbol del proyecto

```text
code/
├── .env
├── .env.example
├── .gitignore
├── AGENTS.md
├── README.md
├── documents/
│   ├── api_docs/
│   │   ├── api.md
│   │   └── api_authorizations.md
│   ├── estructura_del_proyecto.md
│   ├── issue_4_modelo_circuito.md
│   ├── issue_10_ajustes.md
│   ├── issue_15_autorizaciones.md
│   ├── proposito_del_proyecto.md
│   └── rubrica_estimacion.md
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
│   │   │   │   ├── authorizations.py
│   │   │   │   ├── authorized_meals.py
│   │   │   │   ├── deliveries.py
│   │   │   │   ├── general.py
│   │   │   │   ├── personnel.py
│   │   │   │   ├── quotas.py
│   │   │   │   ├── requests.py
│   │   │   │   └── summaries.py
│   │   │   ├── auth/
│   │   │   │   ├── __init__.py
│   │   │   │   └── login.py
│   │   │   ├── catalogs/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── menu_types.py
│   │   │   │   └── staff_types.py
│   │   │   ├── home/
│   │   │   │   ├── __init__.py
│   │   │   │   └── index.py
│   │   │   ├── profile/
│   │   │   │   ├── __init__.py
│   │   │   │   └── show.py
│   │   │   ├── requests.py
│   │   │   ├── sectors/
│   │   │   │   ├── __init__.py
│   │   │   │   └── sectors.py
│   │   │   ├── settings/
│   │   │   │   ├── __init__.py
│   │   │   │   └── index.py
│   │   │   ├── staff/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── create.py
│   │   │   │   ├── delete.py
│   │   │   │   ├── download_csv.py
│   │   │   │   ├── index.py
│   │   │   │   ├── update.py
│   │   │   │   └── upload_csv.py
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
│   │   │   ├── auth/
│   │   │   │   ├── __init__.py
│   │   │   │   └── login.py
│   │   │   ├── catalogs/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── menu_types.py
│   │   │   │   └── staff_types.py
│   │   │   ├── sectors/
│   │   │   │   └── gitkeep
│   │   │   ├── settings/
│   │   │   │   ├── __init__.py
│   │   │   │   └── configuration.py
│   │   │   ├── staff/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── filters.py
│   │   │   │   ├── update.py
│   │   │   │   └── validators.py
│   │   │   └── user/
│   │   │       ├── __init__.py
│   │   │       ├── choices.py
│   │   │       ├── create.py
│   │   │       ├── update.py
│   │   │       └── validators.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── api/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── api_token.py
│   │   │   │   ├── authorizations.py
│   │   │   │   ├── authorized_meals.py
│   │   │   │   ├── deliveries.py
│   │   │   │   ├── personnel.py
│   │   │   │   ├── quotas.py
│   │   │   │   └── requests.py
│   │   │   ├── audit.py
│   │   │   ├── catalogs/
│   │   │   │   ├── __init__.py
│   │   │   │   └── management.py
│   │   │   ├── sectors/
│   │   │   │   ├── __init__.py
│   │   │   │   └── management.py
│   │   │   ├── settings/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── configuration.py
│   │   │   │   └── site.py
│   │   │   ├── staff/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── listing.py
│   │   │   │   └── management.py
│   │   │   ├── summaries.py
│   │   │   ├── users/
│   │   │   │   ├── __init__.py
│   │   │   │   └── management.py
│   │   │   └── user_admin.py
│   │   └── utils/
│   │       ├── __init__.py
│   │       ├── api/
│   │       │   ├── __init__.py
│   │       │   ├── cors.py
│   │       │   ├── decorators.py
│   │       │   ├── errors.py
│   │       │   └── validators/
│   │       │       ├── __init__.py
│   │       │       ├── auth.py
│   │       │       ├── authorization_validators.py
│   │       │       ├── authorized_meals.py
│   │       │       ├── deliveries.py
│   │       │       ├── personnel.py
│   │       │       ├── quota_validators.py
│   │       │       └── requests.py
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
│   │           ├── requests/
│   │           │   ├── form.html
│   │           │   ├── index.html
│   │           │   ├── sector.html
│   │           │   └── show.html
│   │           ├── sectors/
│   │           │   ├── form.html
│   │           │   ├── index.html
│   │           │   └── show.html
│   │           ├── settings/
│   │           │   └── index.html
│   │           ├── staff/
│   │           │   ├── create.html
│   │           │   ├── import.html
│   │           │   ├── index.html
│   │           │   └── update.html
│   │           ├── staff_types/
│   │           │   ├── edit.html
│   │           │   ├── index.html
│   │           │   └── new.html
│   │           ├── summaries/
│   │           │   └── index.html
│   │           └── users/
│   │               ├── create.html
│   │               ├── index.html
│   │               ├── show.html
│   │               └── update.html
│   ├── static/
│   │   ├── style.css
│   │   ├── js/
│   │   │   ├── catalogs/
│   │   │   │   └── delete_modal.js
│   │   │   └── user/
│   │   │       ├── user_delete_modal.js
│   │   │       └── user_form.js
│   │   ├── src/
│   │   │   └── input.css
│   │   └── dist/
│   │       └── output.css
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── constantes.py
│       ├── api/
│       │   ├── api_helpers.py
│       │   ├── cupos_helpers.py
│       │   ├── test_api_acceso.py
│       │   ├── test_api_authorizations.py
│       │   ├── test_api_comidas_autorizadas.py
│       │   ├── test_api_cupos.py
│       │   ├── test_api_endpoints.py
│       │   ├── test_api_entregas.py
│       │   ├── test_api_pedidos.py
│       │   ├── test_api_personnel.py
│       │   └── test_requests_service.py
│       ├── login/
│       │   ├── test_csrf_recovery.py
│       │   ├── test_login_form.py
│       │   └── test_sesion.py
│       ├── meals/
│       │   └── .gitkeep
│       ├── permissions/
│       │   └── test_permisos.py
│       ├── quotas/
│       │   └── test_quota_web.py
│       ├── requests/
│       │   ├── test_pedidos_tres_estados.py
│       │   └── test_requests_web.py
│       ├── sectors/
│       │   ├── test_sector_admin.py
│       │   ├── test_sectores_detalle_eliminacion.py
│       │   ├── test_sectores_form.py
│       │   └── test_sectores_listado.py
│       ├── settings/
│       │   ├── test_maintenance_pagination.py
│       │   ├── test_settings_screen.py
│       │   └── test_settings_service.py
│       ├── staff/
│       │   └── .gitkeep
│       ├── test_catalogs.py
│       ├── test_constraints.py
│       ├── test_listados_paginacion.py
│       ├── test_models_smoke.py
│       └── users/
│           ├── test_bloqueo.py
│           ├── test_user_delete.py
│           ├── test_user_form_validation.py
│           ├── test_user_password_privacy.py
│           ├── test_user_search.py
│           ├── test_user_show.py
│           └── test_user_status.py
```

## 2. Gestión de dependencias

`admin/pyproject.toml`: Python `>=3.14`, Poetry. Dependencias: `flask`, `flask-sqlalchemy`, `sqlalchemy`, `psycopg2-binary`, `flask-session`, `flask-migrate`, `flask-wtf`, `wtforms`, `email-validator`, `bcrypt`, `python-dotenv`. Grupo `test`: `pytest`. Paquetes declarados: `{include = "web", from = "src"}` y `{include = "app"}`.
