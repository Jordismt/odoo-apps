# Instalación, configuración y uso

## Instalación

Haga una copia de la base y del almacén de archivos. Pruebe primero en una copia de ensayo. Sitúe la carpeta `jcs_supplier_cost_guard` en la ruta de complementos, reinicie los procesos de Odoo 19 y actualice la lista de aplicaciones en modo desarrollador. Quite el filtro de aplicaciones, busque **Supplier Cost Guard** e instale o actualice el módulo. Necesita Compras, XlsxWriter y, para los PDF, un wkhtmltopdf funcional con acceso HTTP a Odoo. Active Español en el usuario. No necesita servicios de terceros.

## Primera compra y avisos

1. En **Compra → Pedidos → Solicitudes de presupuesto**, elija proveedor, variante, cantidad y precio. Salga de la celda para ver la variación y el sobrecoste. El precio neto descuenta las bonificaciones de línea y excluye impuestos. Las bajadas no compensan las subidas. Puede activar columnas adicionales y abrir la referencia.
2. Si ha cambiado un pedido de referencia, el tipo de cambio o una regla en otra sesión, pulse **Recalcular**. El botón guarda la solicitud y vuelve a comprobar las condiciones. La confirmación siempre valida en el servidor.
3. Un responsable de Compras puede crear **Reglas de costes** en **Compra → Supplier Cost Guard**. Escoja empresa y revisor. Deje sin rellenar los demás filtros para una regla general. Si indica varios, deben coincidir en la misma línea. La categoría se compara de forma exacta. Todas las reglas aplicables se evalúan.
4. Fije uno o más umbrales positivos. Cero desactiva ese criterio. Se activa si se supera cualquiera de los límites. Los importes se expresan en moneda de empresa. El sobrecoste total se refiere a todo el pedido.
5. Elija alerta interna, actividad, correo al revisor o aprobación obligatoria. El correo y las aprobaciones están desactivados de inicio. Al archivar una regla se deja de aplicar en la siguiente evaluación. Las actividades de este módulo no generan un correo adicional automático.
6. Si corresponde, pulse **Solicitar aprobación**. Un responsable abre **Aprobaciones de costes pendientes**, selecciona **Revisar costes**, escribe el motivo y decide. Un cambio económico puede invalidar la decisión. La aprobación no confirma el pedido ni sustituye la doble validación habitual de Odoo.

## Interpretación de los resultados

Se busca la última compra confirmada con fecha para la misma empresa, proveedor y variante. Se exige igual cantidad física tras convertir unidades compatibles. No se suponen descuentos por volumen. Se comprueban hasta 500 pedidos candidatos. La moneda se convierte al cambio disponible en la fecha del pedido. Si hay varias referencias equivalentes, falta el cambio o la cantidad es distinta, revise el estado antes de interpretar el importe. Una base cero permite calcular la diferencia absoluta, pero el porcentaje queda sin definir. Una primera compra carece de referencia.

Una regla de aprobación también protege las cantidades distintas, los datos inválidos, las referencias ambiguas, la búsqueda incompleta y la falta de conversión. Para una base cero, configure un umbral monetario.

## Historial, análisis y exportación

Las confirmaciones nuevas alimentan el historial. Para las anteriores, el responsable puede pulsar **Reconstruir 100 pedidos** hasta completar la carga o activar la acción planificada de reconstrucción, inicialmente desactivada. La reconstrucción usa el estado actual de los pedidos confirmados y con fecha. No inventa responsables ni recupera revisiones desaparecidas. Quite el filtro **Vigente** para consultar versiones sustituidas o canceladas.

El **Resumen de costes** permite filtrar por empresa, fechas, proveedor, variante y categoría. Cada cifra abre los registros de origen. Se muestran hasta doce meses con compras y ocho filas en cada clasificación. Las fechas corresponden a confirmación, alta de alerta o fecha del pedido. Los importes no convertibles se excluyen del total. La tabla dinámica de incrementos se limita a la empresa principal activa.

En **Comparación de proveedores y márgenes** indique variante, cantidad, unidad y fecha de valoración. Elija un proveedor de referencia para estimar ahorro y un precio de venta neto para analizar el margen. La media es aritmética por línea comparable y **Fuentes** abre las compras. Active las columnas de mínimo y máximo si las necesita. El ajuste de Compras fija un margen objetivo por empresa, inicialmente del 30 %. La simulación no cambia precios ni valores contables.

En el historial filtrado, seleccione las filas y use **Acciones** para Excel o CSV, hasta 10 000 filas, o **Imprimir** para PDF, hasta 1000. Se aplican los permisos y las empresas habilitadas. Para incidencias, comunique al autor la versión, los pasos reproducibles y un ejemplo anonimizado mediante el canal de asistencia de la compra. No adjunte credenciales ni bases de datos.
