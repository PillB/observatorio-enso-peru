# En el mapa de alimentos, qué más pasa donde sube el precio

El mapa decía cuánto subió y no qué pasaba ahí. Una vía cerrada, una emergencia de combustible o un huaico estaban en otra pantalla.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las vías cerradas y el combustible ya se entregan sin cuenta; los avisos de huaicos y ríos están en `data/feed.json`; la cosecha en riesgo, en el archivo de la página | `cada señal sale del dato de su fuente y solo donde pasa` |
| R1 | Un ícono por señal en el departamento, y la lista entera al abrirlo. Se quitan con una casilla | `test_los_iconos_se_quitan_y_vuelven_y_lo_que_no_se_leyo_se_dice` |
| R2 | WCAG 1.4.1: cuatro dibujos distintos, no cuatro colores. Coincidir en un lugar no es ser la causa, y se dice en el mapa y en el departamento | `en el mapa van los íconos de cada departamento, uno al lado del otro, y en el borde de abajo suben` |
| R3 | Otras dos rutas. Un modelo que reparta el alza entre causas: con un mes y 19 departamentos no se puede estimar, y daría una cifra falsa. Dibujar cada vía sobre el mapa: ya existe en la capa de vías, y aquí taparía los precios | `la comparación usa la mediana de cada grupo y calla con menos de tres departamentos de un lado` |
| R4 | Cinco maneras de equivocarse, abajo | `lo que no se leyó, o es viejo, no se cuenta como «no pasa nada»` |
| R5 | `alimentos-senales.js` usa las cuentas de `capas.js` y de `avisos-hoy.js`: el mapa de «Cómo amaneció» y este no pueden decir dos cosas | `cada señal sale del dato de su fuente y solo donde pasa` |
| R6 | Seis mutaciones, cada una hizo fallar una prueba: el plazo del robot, contar el paso restringido como cierre, callar que faltan los ríos, el corte de la cosecha, la mediana y el borde de abajo | `lo que no se leyó, o es viejo, no se cuenta como «no pasa nada»` |
| R7 | Si una fuente no llega, su ícono no sale y la leyenda la nombra; en el departamento dice «s/d» | `test_los_iconos_se_quitan_y_vuelven_y_lo_que_no_se_leyo_se_dice` |
| R8 | Cada señal ya se guarda por día donde se lee: las vías, en la rama `data-vias-mtc`; las normas de combustible, con sus fechas, en la memoria del robot. Los ríos y huaicos quedan en esa memoria con el trabajo que los anota cada día. No se agrega otra copia | sin prueba: es de esos lectores |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Alguien lee el ícono como la causa del alza | Fixed: la casilla y la lista se llaman «Qué más pasa», no «Por qué sube», y ningún texto dice que sea la causa. `test_los_iconos_se_quitan_y_vuelven_y_lo_que_no_se_leyo_se_dice` |
| Un silencio se toma por calma | Fixed: `lo que no se leyó, o es viejo, no se cuenta como «no pasa nada»` |
| Una vía ya abierta sigue marcada | Fixed: si el robot lleva 24 horas sin escribir, no se marca. `lo que no se leyó, o es viejo, no se cuenta como «no pasa nada»` |
| La quinua en riesgo pinta media sierra y el ícono deja de decir algo | Fixed: en el mapa del costo cuentan arroz, papa y maíz. `la cosecha se marca desde la mitad del cultivo: en el costo, arroz, papa y maíz; en el mapa de un alimento, solo el suyo` |
| Los íconos tapan departamentos chicos o el toque | Fixed: no reciben el toque, y se pueden quitar. `test_los_iconos_se_quitan_y_vuelven_y_lo_que_no_se_leyo_se_dice` |

## Lo que se cede

| Nº | Qué | Por qué se acepta |
|---|---|---|
| T1484 | «Media cosecha o más en riesgo» es un corte del equipo, no del SENAMHI | Con menos, el ícono sale en casi todos. Es provisional, como los demás umbrales |
| T1485 | El ícono de huaico o río sale solo en rojo; el naranja se lee en el departamento | En una temporada de lluvias el naranja cubre medio país y no separaría nada |
| T1486 | El ícono va en el departamento y no en el punto de la vía | El precio se mide por departamento. El punto está en la capa de vías |
