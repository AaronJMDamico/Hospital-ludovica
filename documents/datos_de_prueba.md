# Datos de prueba y cuentas iniciales (`seeds.py`)

> Guía de referencia rápida con las credenciales, personal, cupos, pedidos y configuración inicial que genera `admin/app/database/seeds.py` para desarrollo y pruebas locales.
>
> **Importante:** Estas credenciales y datos son **solo para desarrollo y demostración**. Nunca deben usarse en un entorno de producción con información real.

---

## 1. Cuentas para iniciar sesión

Todas las cuentas creadas por el seed comparten la misma contraseña inicial: **`CambiarInmediatamente123`**.

| Aplicación | Rol | Email | Contraseña | Nombre y apellido | DNI | Sector asignado | Uso / Pantallas principales |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `admin/` (Flask) | `Administrador` | `admin@hospital-ludovica.gob.ar` | `CambiarInmediatamente123` | Administrador Sistema | `00000000` | — | Panel privado (`http://localhost:5000`), gestión de usuarios, sectores, catálogos y configuración |
| `portal/` (Vue) | `Jefe de Servicio` | `jefe.quirofano@hospital-ludovica.gob.ar` | `CambiarInmediatamente123` | Roberto Salazar | `80000001` | `Quirofano` | `/pedidos`, historial, edición de pedidos y personal de `Quirofano` |
| `portal/` (Vue) | `Jefe de Servicio` | `jefe.laboratorio@hospital-ludovica.gob.ar` | `CambiarInmediatamente123` | Elena Duarte | `80000002` | `Laboratorio De Guardia` | `/pedidos`, historial, edición de pedidos y personal de `Laboratorio De Guardia` |
| `portal/` (Vue) | `Servicio de Alimentacion` | `alimentacion@hospital-ludovica.gob.ar` | `CambiarInmediatamente123` | Marta Villalba | `80000003` | — | `/autorizaciones/pendientes`, `/cupos`, `/resumenes`, `/reportes`, `/almuerzos-residentes` |
| `portal/` (Vue) | `Sector Comedor` | `comedor@hospital-ludovica.gob.ar` | `CambiarInmediatamente123` | Carlos Peralta | `80000004` | — | `/entrega` (Modo Kiosco para registro de entregas por DNI) |

---

## 2. Personal (`Staff`) de prueba

### Personal fijo (10 personas en 5 sectores demo)

Útil para cargar pedidos, consultar comidas autorizadas y probar entregas en el Kiosco ingresando su DNI.

| Sector | DNI | Nombre y apellido | Tipo de menú |
| --- | --- | --- | --- |
| `Quirofano` | `90000001` | Lucia Fernandez | `general` |
| `Quirofano` | `90000002` | Martin Gomez | `vegetariano` |
| `Laboratorio De Guardia` | `90000003` | Sofia Ramirez | `general` |
| `Laboratorio De Guardia` | `90000004` | Diego Acosta | `celiaco` |
| `Hemoterapia` | `90000005` | Carla Benitez | `vegetariano` |
| `Hemoterapia` | `90000006` | Pablo Sosa | `general` |
| `Rayos` | `90000007` | Valeria Molina | `general` |
| `Rayos` | `90000008` | Nicolas Ibarra | `celiaco` |
| `Esterilizacion` | `90000009` | Julieta Rios | `vegetariano` |
| `Esterilizacion` | `90000010` | Gaston Paz | `general` |

### Residentes activos (3 personas, sin sector fijo)

Creados para probar la generación de almuerzos de residentes en `/almuerzos-residentes` (rol `Servicio de Alimentacion`).

| DNI | Nombre y apellido | Tipo de menú |
| --- | --- | --- |
| `90000011` | Agustina Ledesma | `general` |
| `90000012` | Franco Herrera | `vegetariano` |
| `90000013` | Camila Vega | `celiaco` |

---

## 3. Cupos iniciales por sector (`CUPOS_DEMO`)

Se cargan para probar el cálculo automático de condición `Regular` vs. `Excepcion` y los reportes de desvíos.

| Sector | Desayuno | Almuerzo | Merienda | Cena |
| --- | :---: | :---: | :---: | :---: |
| `Quirofano` | 2 | 1 | 2 | 1 |
| `Laboratorio De Guardia` | 1 | 2 | 1 | 1 |
| `Hemoterapia` | — | 2 | — | 2 |
| `Rayos` | 2 | 1 | — | — |
| `Esterilizacion` | — | 2 | — | 1 |

---

## 4. Pedidos, autorizaciones y entregas precargadas

El seed genera **dos conjuntos de pedidos**: uno operativo con fechas dinámicas (**hoy** y **mañana**) y otro histórico (septiembre y octubre de 2026) pensado para probar resúmenes y reportes.

### 4.1. Pedidos operativos actuales (fechas dinámicas: hoy y mañana)

Calculados según `fecha_actual_del_negocio()` al momento de ejecutar el seed:

- **Pedidos para HOY (`Autorizado`) — `Quirofano` y `Laboratorio De Guardia`**
  - Listos para probar entregas en **Modo Kiosco (`/entrega`)** como `Sector Comedor`.
  - Incluyen las **4 comidas** (`Desayuno`, `Almuerzo`, `Merienda`, `Cena`) para las 2 personas de cada sector (8 comidas autorizadas por sector, 16 en total).
  - Condición `Excepcion` en el Almuerzo de la segunda persona de cada sector (`Martin Gomez` y `Diego Acosta`); el resto `Regular`.
  - **1 entrega ya registrada hoy (08:15 hs):** `Desayuno` de **Lucia Fernandez** (DNI `90000001`, `Quirofano`). Las restantes 15 comidas quedan autorizadas y pendientes de entrega.

- **Pedidos para MAÑANA (`Confirmado` / pendiente) — `Quirofano` y `Laboratorio De Guardia`**
  - Listos para probar **edición o eliminación** como `Jefe de Servicio` o **autorización / rechazo** como `Servicio de Alimentacion`.
  - Incluyen **3 comidas** (`Desayuno`, `Almuerzo`, `Cena`) para las 2 personas de cada sector (6 comidas por sector).
  - Condición `Excepcion` en el Almuerzo de `Martin Gomez` y `Diego Acosta`; el resto `Regular`.

### 4.2. Pedidos históricos para resúmenes y reportes (septiembre y octubre 2026)

Generan **10 pedidos** (40 comidas solicitadas, **30 autorizadas** y **10 entregadas**), distribuidos en 5 sectores y 2 meses para probar `/api/summaries/*`, `/resumenes` y `/reportes`.

| # | Sector | Fecha | Comidas pedidas | Estado | Autorizadas | Notas |
| :---: | --- | --- | --- | --- | :---: | --- |
| 0 | `Quirofano` | `2026-09-21` | Almuerzo, Cena | `Autorizado` | 4 / 4 | Todas `Regular` |
| 1 | `Quirofano` | `2026-10-05` | Desayuno, Almuerzo | `Autorizado` (parcial) | 3 / 4 | 2.ª persona en `Excepcion`; última comida sin autorizar |
| 2 | `Laboratorio De Guardia` | `2026-09-22` | Almuerzo, Cena | `Autorizado` | 4 / 4 | Todas `Regular` |
| 3 | `Laboratorio De Guardia` | `2026-10-06` | Desayuno, Almuerzo | `Autorizado` | 4 / 4 | 2.ª persona en `Excepcion` |
| 4 | `Hemoterapia` | `2026-09-23` | Almuerzo, Cena | `Rechazado` | 0 / 4 | Motivo: *"Excede el cupo disponible del sector."* |
| 5 | `Hemoterapia` | `2026-10-07` | Desayuno, Almuerzo | `Autorizado` | 4 / 4 | 2.ª persona en `Excepcion` |
| 6 | `Rayos` | `2026-09-24` | Almuerzo, Cena | `Autorizado` (parcial) | 3 / 4 | Última comida sin autorizar |
| 7 | `Rayos` | `2026-10-08` | Desayuno, Almuerzo | `Autorizado` | 4 / 4 | 2.ª persona en `Excepcion` |
| 8 | `Esterilizacion` | `2026-09-25` | Almuerzo, Cena | `Autorizado` | 4 / 4 | Todas `Regular` |
| 9 | `Esterilizacion` | `2026-10-09` | Desayuno, Almuerzo | `Rechazado` | 0 / 4 | Motivo: *"Excede el cupo disponible del sector."* |

- **Entregas históricas:** se registran **10 entregas** (a las 12:30 hs de cada fecha), correspondientes a los primeros 10 almuerzos autorizados del bloque histórico. El resto queda autorizado sin entregar para que los resúmenes reflejen diferencias.

---

## 5. Configuración general y catálogos iniciales

### Horarios iniciales (`Configuration`)

| Parámetro | Valor inicial |
| --- | --- |
| Desayuno | `07:00` a `10:00` |
| Almuerzo | `12:00` a `15:00` |
| Merienda | `15:00` a `18:00` |
| Cena | `19:00` a `22:00` |
| Horario de corte de pedidos | `18:00` |

### Catálogos base

- **Tipos de personal:** `residente` (no requiere sector), `personal fijo` (requiere sector).
- **Tipos de menú:** `general`, `vegetariano`, `celiaco`.
- **Tipos de comida:** `Desayuno`, `Almuerzo`, `Merienda`, `Cena`.
- **Estados de pedido:** `Confirmado`, `Autorizado`, `Rechazado`.
- **Condiciones de solicitud:** `Regular`, `Excepcion`.
- **Sectores:** se precargan los **36 sectores activos** de la consigna (los 5 con datos de demostración son `Quirofano`, `Laboratorio De Guardia`, `Hemoterapia`, `Rayos` y `Esterilizacion`).

---

## 6. Cómo ejecutar los seeds

Los seeds son **idempotentes** (no duplican datos si ya existen) y se ejecutan automáticamente al iniciar Flask (`create_app()`). También pueden correr manualmente desde la carpeta `admin/`:

```bash
poetry run flask --app web:create_app seed
```
