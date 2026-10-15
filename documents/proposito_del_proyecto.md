# Propósito del proyecto

## 1. Qué es

Aplicación web para digitalizar el circuito completo de solicitud, autorización y entrega de comidas del **Servicio de Alimentación y Dietética del Hospital Interzonal de Agudos Especializado en Pediatría "Sor María Ludovica"**.

Destinatario: personal autorizado de los diferentes sectores / servicios del hospital (no pacientes).

Reemplaza el proceso actual basado en planillas en papel, listados impresos, comunicaciones telefónicas y controles manuales.

## 2. Problema que resuelve

La falta de integración entre las etapas del circuito provoca:

- Pedidos duplicados o superiores a las necesidades reales.
- Inconsistencias entre cantidades solicitadas, autorizadas y entregadas.
- Cambios de personal o de guardias no comunicados oportunamente.
- Verificaciones y llamados constantes entre sectores.
- Falta de trazabilidad sobre quién solicitó, autorizó y retiró cada comida.
- Dificultades para controlar los diferentes tipos de menú.
- Escasa información consolidada para auditoría, planificación y control del gasto.
- Desperdicio de alimentos por sobrepedidos o entregas no registradas.

## 3. Para qué sirve / objetivos

- Coordinar en un solo sistema las tres instancias del circuito:
  1. **Declaración**: cada sector informa las viandas que necesita.
  2. **Revisión y autorización**: el Servicio de Alimentación revisa, ajusta, autoriza o rechaza.
  3. **Entrega**: el Sector Comedor verifica autorizaciones, entrega y registra quién retira.
- Mantener diferenciadas en todo momento las cantidades **pedidas, autorizadas y entregadas**.
- Gestionar de forma independiente **desayuno, almuerzo, merienda y cena**.
- Distinguir los tipos de menú: **General, Vegetariano, Celíaco**.
- Manejar **cupos por sector y tipo de comida**: lo que entra dentro del cupo es solicitud **Regular**, lo que lo excede es **Excepción** (identificado automáticamente en la carga).
- Registrar fecha, hora y usuario responsable de cada operación relevante.
- Conservar historial para garantizar trazabilidad integral.
- Proveer resúmenes, estadísticas e historiales por período, sector, tipo de comida y tipo de menú para control, planificación y auditoría.
- Reducir errores, desperdicios y gasto.

## 4. Usuarios / roles

| Rol | Responsabilidad |
|---|---|
| **Jefe de Servicio** | Registra y consulta los pedidos nominados de su sector. Gestiona desayuno/almuerzo/merienda/cena por separado. Usa automáticamente el menú asociado a cada persona. Carga diaria, semanal o mensual. Ve cupos Regular/Excepción. Modifica pedidos solo mientras no estén autorizados o rechazados. Varios jefes pueden gestionar el mismo sector. |
| **Servicio de Alimentación** | Revisa pedidos de todos los sectores. Autoriza o no autoriza de forma nominada, individual o masiva. Puede rechazar un pedido completo. Consulta cupos, que son de solo lectura desde la aplicación. No sobrescribe el pedido original: la autorización vive separada. Obtiene totales y exporta listados. |
| **Sector Comedor** | Busca personas por DNI/nombre/apellido. Consulta comidas autorizadas por fecha. Registra entrega de una o varias comidas en una misma operación, permitiendo retiro en representación de otros. Impide doble entrega de la misma comida. |
| **Administrador** | (Aplicación privada, Etapa 1). Gestiona usuarios, roles, sectores, personal, tipos de menú y parámetros generales. No administra cupos. |

Reglas transversales: todos los pedidos son **nominados**; las modificaciones de datos de una persona no alteran pedidos históricos; una persona inactiva no entra en nuevos pedidos pero sigue visible en el historial; los cupos registrados se consultan y se aplican al clasificar nuevos pedidos.