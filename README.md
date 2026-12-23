# Supplier Cost Guard para Odoo 19

**Módulo de Compras desarrollado por Jordi Casanova.** Detecta subidas de precio mientras el comprador edita una solicitud de presupuesto, muestra de qué pedido sale el precio de referencia y permite exigir aprobación antes de confirmar la compra.

En una compra de prueba de 120 unidades, el precio neto subió de 21,50 a 23,50 USD por unidad. Odoo mostró un **9,30 % de subida y 240 USD de sobrecoste estimado** en el propio formulario. [Ver la solicitud en Odoo](jcs_supplier_cost_guard/README.md#1-detectar-la-subida-en-la-solicitud).

![Panel de Supplier Cost Guard en Odoo 19 con filtros, sobrecoste mensual, alertas y aprobaciones pendientes](jcs_supplier_cost_guard/static/description/overview-es.png)

*Captura de Odoo 19 Community con datos de prueba.*

El proyecto combina extensiones de modelos de Odoo en **Python**, reglas de acceso multiempresa, un panel en **Owl**, informes **QWeb** y pruebas de integración con `TransactionCase` y `Form`. La versión `19.0.2.0.0` registró **22 pruebas superadas** tanto en instalación limpia como en actualización. [Consultar la validación](jcs_supplier_cost_guard/docs/VALIDATION.md).

- [Recorrido del módulo con capturas, instalación y enlaces al código](jcs_supplier_cost_guard/README.md)
- [Guía de configuración y uso en español](jcs_supplier_cost_guard/docs/GUIA_ES.md)
- [Architecture and test commands (English)](jcs_supplier_cost_guard/docs/TECHNICAL.md)
- [Licencia OPL-1](jcs_supplier_cost_guard/LICENSE)
