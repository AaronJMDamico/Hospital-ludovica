## Autorización de pedidos

Rol: Servicio de Alimentación (permiso `pedido_autorizar`; el rechazo usa `pedido_rechazar`). Jefe de Servicio y Sector Comedor reciben 403.
Un pedido en estado `Confirmado` está pendiente; se resuelve una sola vez (`Autorizado` o `Rechazado`). La solicitud original nunca se modifica.

### GET /api/authorizations
Filtros (query, todos opcionales): `fecha_desde`, `fecha_hasta` (AAAA-MM-DD), `sector_id`, `tipo_comida_id`, `tipo_menu_id`, `estado` (`confirmado|autorizado|rechazado`), `pagina`, `por_pagina` (máx. 25), `agrupar=fecha`.
Con `agrupar=fecha` devuelve solo las fechas que tienen pedidos: `{fecha, pedidos, confirmado, autorizado, rechazado}`.
Salida: `{items, pagina, por_pagina, total, paginas}`. Cada item: `id`, `fecha`, `sector`, `estado`, `totales` (`pedidas`, `autorizadas`, `por_comida_menu`). `autorizadas` es `null` mientras el pedido está pendiente.
Errores: 400 filtros inválidos.

### GET /api/authorizations/{request_id}
Detalle del pedido: lo mismo que el listado más `solicitudes` (`detalle_id`, `persona`, `tipo_comida`, `tipo_menu`, `condicion`, `autorizada`: `null` si está pendiente) y `resolucion` (`usuario_id`, `fecha_hora`, `motivo_rechazo`; `null` si está pendiente).
Errores: 404.

### PUT /api/authorizations/{request_id}
Body: `{"solicitudes": [{"detalle_id": 12, "autorizada": true}, ...]}`. Deben venir todas las solicitudes del pedido, cada una con su decisión (la selección masiva es solo de la interfaz). Las cantidades autorizadas se calculan en el servidor. Todo o nada.
Salida: el pedido actualizado (mismo formato que el detalle).
Errores: 404 el pedido no existe; 409 ya está autorizado o rechazado; 400 body inválido, solicitud que no pertenece al pedido o solicitudes faltantes.

### POST /api/authorizations/{request_id}/reject
Body opcional: `{"motivo": "texto de hasta 255 caracteres"}`.
Salida: el pedido en estado `Rechazado`.
Errores: 404; 409 ya estaba autorizado o rechazado; 400 motivo inválido.
