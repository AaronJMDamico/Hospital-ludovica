## Resúmenes

Los tres resúmenes comparten filtros y agrupamientos, y cuentan comidas solicitadas nominalmente (`pedido_detalle`) sobre la fecha del pedido, así las columnas son comparables. El Jefe de Servicio solo ve su propio sector (el `sector_id` que mande se ignora y se usa el suyo; sin sector asignado recibe 403).

El parámetro opcional `condicion` acepta `regular`, `excepcion` o `todas`.
Con `todas`, la respuesta incluye `totales_por_condicion` con los apartados
`regular`, `excepcion`, `general` y `residentes`. El apartado `residentes`
informa por separado los almuerzos del sector `Residentes` generados por
Servicio de Alimentación, que no tienen condición Regular o Excepción. Los
residentes que reciben comidas dentro de otro sector se mantienen en los
totales de ese sector.

Roles: `pedidos` lo ven Servicio de Alimentación y Jefe de Servicio (solo su sector); `autorizaciones` y `entregas`, Servicio de Alimentación. Todos exigen el permiso `resumen_index`.

### GET /api/summaries/requests
Totales de comidas pedidas según el agrupamiento.
Filtros (query, todos opcionales): `desde`, `hasta` (AAAA-MM-DD), `sector_id`, `tipo_comida_id`, `tipo_menu_id`, `condicion` (`regular`, `excepcion` o `todas`) y `agrupar` (se puede repetir o separar con comas: `dia`, `semana`, `mes` — solo uno temporal a la vez — `sector`, `comida`, `tipo_menu`, `condicion`).
Salida: `{resumen: "pedidos", filtros, totales: {pedidas}, resultados: [{grupo, pedidas}]}`. `filtros` trae los efectivamente aplicados (ya con el alcance por sector).
Errores: 400 filtros o agrupamiento inválidos; 403 sin permiso o jefe sin sector.

Con `formato=csv`, requiere `fecha_inicio` y `fecha_fin`, no pagina y devuelve
`text/csv`. Esta variante solo está disponible para Servicio de Alimentacion.

### GET /api/summaries/authorizations
Totales pedidos vs. autorizados con su diferencia.
Mismos filtros y agrupamientos que el resumen de pedidos.
Salida: `{resumen: "autorizaciones", filtros, totales, resultados}` con columnas `pedidas`, `autorizadas` y `diferencia` (= pedidas − autorizadas).
Errores: 400; 403 (Jefe de Servicio incluido: no tiene acceso a este resumen).

Con `formato=csv`, requiere `fecha_inicio` y `fecha_fin` y solo está disponible
para Servicio de Alimentacion.

### GET /api/summaries/deliveries
Totales autorizados vs. entregados con su diferencia.
Mismos filtros y agrupamientos.
Salida: `{resumen: "entregas", filtros, totales, resultados}` con columnas `autorizadas`, `entregadas` y `diferencia` (= autorizadas − entregadas).
Errores: 400; 403 (Jefe de Servicio incluido).

Con `formato=csv`, requiere `fecha_inicio` y `fecha_fin` y solo está disponible
para Servicio de Alimentacion.

### GET /api/deliveries/summary
Resumen autorizado vs. entregado por comida y tipo de menú, pensado para el control del día en el comedor.
Roles: Sector Comedor y Servicio de Alimentación (permiso `resumen_index`).
Filtros (query, todos opcionales): `fecha` (AAAA-MM-DD, por defecto hoy), `sector_id`, `tipo_comida_id`.
Salida: `{resumen: "entregas", filtros, totales, resultados}` agrupado siempre por comida y tipo de menú.
Errores: 400 fecha o filtros inválidos; 403 sin permiso.
