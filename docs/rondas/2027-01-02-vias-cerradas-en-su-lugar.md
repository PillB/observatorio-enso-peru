# 2027-01-02 · Las vías cerradas, en su lugar y con su motivo

Pregunta del propietario: por qué el mapa de «Alimentos» decía «Sin dato ahora: vía cerrada», si leemos al MTC. También pidió que se vea dónde está cortada cada vía, qué la cerró y por dónde ir.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El 1 de enero el MTC no publicó. Su reporte del 31 de diciembre pasó las 36 horas, y el mapa quitaba todo lo atrasado. Las 22 vías cerradas estaban en el documento, cada una con su kilómetro y su causa | `test_sin_reporte_nuevo_del_mtc_se_ven_las_vias_cerradas_con_su_fecha_y_su_motivo` |
| R1 | Qué hay: el MTC da la vía, el kilómetro, la causa, el punto y a veces la ruta alterna. La SUTRAN rechaza la lectura automática («no hay acceso autorizado»): no se copia nada, y va el enlace a su mapa | Sin prueba: es una lectura |
| R2 | La lista de desvíos ya sabe qué ruta rodea cada cierre, y solo la usaba el mapa principal | `la ficha dice qué cerró cada vía, lo cerrado entre Lima y el departamento, y por dónde ir` |
| R3 | Rutas, abajo | `si el MTC no publica, su último reporte sigue en el mapa con su fecha; lo que no traía no se da por abierto` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `HORAS_ULTIMO` en `capa-vias.js`, `ponCierres` en `senales.js`, la ficha en `alimentos-vias.js`. Los dos mapas usan el mismo dibujo | `tablero-senales.test.mjs`, `tablero-alimentos-senales.test.mjs` |
| R6 | 23 cambios hechos a propósito. Cuatro pasaban: faltaba probar las provincias, la tabla por tema, una vía que no viene de Lima y un reporte sin cierres. Ahora los 23 hacen fallar su prueba | Las mismas |
| R7 | En el navegador, a 1366 y 390 px, con el documento real del 2 de enero. El número dentro del triángulo no se leía y se quitó: el título dice cuántas son | `test_sin_reporte_nuevo_cada_via_cerrada_sigue_en_su_lugar_y_con_su_fecha` |
| R8 | El robot lista las vías los mismos cinco días que la página las muestra | `test_el_robot_lista_las_vias_los_mismos_dias_que_la_pagina_las_muestra` |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Subir las 36 horas de la fuente | Un reporte viejo pasaría por el de hoy, sin decirlo |
| Solo explicar por qué falta | El dato existe: la Panamericana seguía cortada y el mapa callaba |
| **Mostrar el último reporte con su fecha, hasta cinco días** | Elegida: dice lo que se sabe y de cuándo es |

1. Una vía ya se abrió y el mapa la sigue dando por cerrada. Trade-off T1084: la fecha del reporte va en la leyenda y en la ficha.
2. Un departamento sin cierres en un reporte viejo se lee como «sin alerta». Fixed: va como sin dato, y no suma en «Dónde coinciden» (`si el MTC no publica, su último reporte sigue en el mapa con su fecha; lo que no traía no se da por abierto`).
3. El mapa compara el alza del costo donde hay señales y donde no, y cuenta como «sin nada» lo que no se sabe. Fixed: no entra (`lo que el último reporte no traía cerrado va «s/d» en la ficha, y no cuenta entre los que no tienen nada`).
4. Un cierre sin punto se dibuja lejos del daño. Fixed: va en el centro del distrito y su título lo dice (`la marca va en el punto que da el MTC; sin él, en el centro del distrito, y lo dice`).
5. El reporte cuenta un cierre y no lo ubica. Fixed: el triángulo queda junto al número de su departamento (`senalesDe`).
6. Una ruta que todavía no se abre se ofrece como salida. Fixed: solo van las que están en uso, con el día en que se confirmaron (`la ficha dice qué cerró cada vía, lo cerrado entre Lima y el departamento, y por dónde ir`).
7. «Entre Lima y Moquegua» culpa a un corte de una falta de combustible. Fixed: dice qué está cerrado en el camino y no que sea la causa.
8. El MTC no publica en más de cinco días. Gap: el mapa dice «s/d» y de qué día fue el último reporte.

## Compensaciones

- **T1084.** Hasta cinco días se ve el último reporte, aunque una vía ya esté abierta. Callar un cierre que sigue cuesta más que mostrar uno resuelto con su fecha.
- **T1085.** Los triángulos que se taparían van en uno solo. De cerca se separan, y la ficha nombra cada vía.
- **T1086.** «Entre Lima y…» solo mira la Panamericana y la Carretera Central hasta Junín. Hay otras rutas, y la ficha no dice que el departamento quedó aislado.
- **T1087.** El mapa marca solo lo que trae el MTC. Los cierres de la lista revisada a mano siguen en la capa de desvíos.

La prueba completa en GitHub encontró un defecto más: el triángulo era un `path[data-depto]`, igual que el departamento. Con una vía cerrada a la vista, el toque sobre
el mapa encontraba dos formas y, de cerca, las quebradas dejaban de decir su nombre. Ahora el triángulo es un `polygon` y `path[data-depto]` vuelve a ser solo el departamento;
lo cuidan las pruebas de `test_tablero_cauces.py`, que no se tocaron.
