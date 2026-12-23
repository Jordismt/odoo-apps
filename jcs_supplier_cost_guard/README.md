# Supplier Cost Guard

**Control de costes de proveedor integrado en Compras de Odoo 19.** Desarrollado por Jordi Casanova para que el comprador pueda ver cuánto ha subido una referencia, comprobar el pedido que justifica la comparación y pedir una revisión antes de confirmar.

Odoo 19 Community · Python y ORM de Odoo · Owl · QWeb · Interfaz en español e inglés

## Demostración

Las capturas se tomaron en Odoo 19 Community con datos de prueba.

### 1. Detectar la subida en la solicitud

En la captura, una solicitud de presupuesto (RFQ) de **120 unidades** pasa de un precio neto de **21,50 a 23,50 USD por unidad**. Al salir de la celda, Odoo muestra **+9,30 %** y un **sobrecoste estimado de 240 USD** antes de guardar. La línea enlaza al pedido confirmado **P00149** para comprobar la referencia.

![Solicitud sin guardar que muestra el precio anterior, una subida del 9,30 %, 240 USD de sobrecoste y el pedido P00149](static/description/rfq.png)

### 2. Revisar la compra antes de confirmarla

Un responsable puede configurar umbrales por porcentaje, importe unitario o sobrecoste total, con filtros por empresa, proveedor, variante o categoría. Una regla puede generar un aviso, asignar una actividad o exigir aprobación. El responsable registra su decisión y el motivo. El servidor comprueba la aprobación al confirmar y la reevalúa si cambian las condiciones de la compra. [Ver una solicitud pendiente de revisión en móvil](static/description/rfq-mobile.png).

### 3. Pasar del resumen al pedido original

El panel reúne sobrecoste mensual, gasto neto, alertas y aprobaciones pendientes. Permite filtrar por empresa, fechas, proveedor, variante y categoría. Los indicadores, barras y clasificaciones abren los registros que explican cada cifra.

![Panel en español con el sobrecoste por mes, las variantes con mayores subidas y el desglose por proveedor](static/description/overview-es.png)

### 4. Comparar proveedores y simular el margen

Para una misma variante y cantidad física, el asistente muestra el último coste comparable de cada proveedor, su media y los pedidos de origen. Con un precio de venta neto se puede simular el margen bruto y calcular el precio de venta necesario para alcanzar un margen objetivo.

![Asistente que compara dos proveedores para 120 unidades y muestra el ahorro potencial, el margen y el precio para alcanzar el objetivo](static/description/compare.png)

<details>
<summary>Más capturas del historial, la tabla dinámica y el panel móvil</summary>

**Historial de costes.** Conserva las versiones vigentes, sustituidas y canceladas. Desde los registros seleccionados se puede exportar a Excel o CSV e imprimir un PDF.

![Historial con el pedido de origen, los precios netos, la variación y el sobrecoste de cada línea](static/description/history.png)

**Tabla dinámica.** Agrupa el sobrecoste y el gasto neto de las líneas con subidas por variante y proveedor.

![Tabla dinámica con variantes en filas y proveedores en columnas](static/description/pivot.png)

**Panel en móvil.** Los filtros y los indicadores se adaptan a una pantalla de 390 px.

<img src="static/description/mobile.png" alt="Panel de costes en móvil con filtros, indicadores y gráfico mensual" width="300">

</details>

## Implementación en Odoo

- **Modelos y cálculo.** Se amplían `purchase.order` y `purchase.order.line` con campos calculados que funcionan también en borradores sin guardar. La referencia se busca para la misma empresa, proveedor, variante y cantidad física. El cálculo aplica descuentos de línea, excluye impuestos y convierte unidades compatibles y divisas con el tipo de cambio aplicable. La pantalla indica cuándo faltan datos comparables. [Ver el cálculo en las líneas de compra](models/purchase_order_line.py).
- **Aprobación y permisos.** La validación se integra en la confirmación y en los cambios de estado del pedido. Los grupos de Compras controlan quién configura y aprueba, y las reglas de registro limitan los datos a las empresas habilitadas. [Ver el flujo de compra](models/purchase_order.py) · [Ver las reglas multiempresa](security/rules.xml).
- **Interfaz e informes.** El panel es una acción cliente Owl que consulta el ORM y abre vistas nativas de Odoo. El historial conserva cambios y admite reconstrucción por lotes de pedidos previos. Los informes usan QWeb para PDF y XlsxWriter para Excel. [Ver el panel](static/src/dashboard.js) · [Ver el historial](models/history.py) · [Ver el informe QWeb](report/costs.xml).
- **Pruebas.** La validación de la versión `19.0.2.0.0` registró 22 pruebas superadas tanto en instalación limpia como en actualización. La suite cubre borradores, descuentos, divisas, aprobaciones y acceso multiempresa, entre otros casos. También se verificaron las descargas y el flujo en navegador de escritorio y móvil. [Ver la suite](tests/test_guard.py) · [Ver los resultados de validación](docs/VALIDATION.md).

## Instalar y probar

Requiere **Odoo 19**, el módulo estándar **Compras** (`purchase`) y **XlsxWriter** en el entorno Python de Odoo. La generación de PDF usa wkhtmltopdf a través del motor de informes de Odoo. La versión se validó en Odoo 19 Community con PostgreSQL 15 en Docker. Enterprise y Odoo.sh quedan pendientes de validación. La instalación requiere un entorno que admita addons Python personalizados.

1. Añade la carpeta `jcs_supplier_cost_guard` a una ruta de `addons_path` y reinicia Odoo.
2. Activa el modo desarrollador, actualiza la lista de aplicaciones y quita el filtro **Aplicaciones**. Busca **Supplier Cost Guard** e instálalo.
3. En una base de pruebas y con un usuario de Compras, confirma un pedido de 120 unidades a 21,50 por unidad, sin descuentos ni impuestos incluidos en el precio. Crea una segunda solicitud con la misma empresa, proveedor, variante, cantidad y moneda. Escribe 23,50 en el precio unitario y sal de la celda para ver el sobrecoste de 240 en la moneda del pedido.
4. Abre **Compra → Supplier Cost Guard** para explorar el resumen. Las nuevas confirmaciones alimentan el historial. Para cargar pedidos anteriores, un responsable puede usar **Reconstruir 100 pedidos**. Las reglas de aprobación y el correo se activan al configurarlos.

Para actualizar una instalación, haz una copia de la base y del filestore, prueba en un entorno de ensayo y actualiza el módulo desde Aplicaciones. [Consultar la guía de instalación y uso](docs/GUIA_ES.md).

## Documentación y licencia

- [Guía de configuración y uso en español](docs/GUIA_ES.md) · [English user guide](docs/USER_GUIDE.md)
- [Arquitectura, límites y comandos de pruebas](docs/TECHNICAL.md)
- [Soporte y preguntas frecuentes](docs/SUPPORT.md) · [Historial de versiones](CHANGELOG.md)
- [Licencia Odoo Proprietary License (OPL-1)](LICENSE)
