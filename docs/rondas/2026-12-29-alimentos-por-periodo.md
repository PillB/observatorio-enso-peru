# 2026-12-29 · La ayuda en alimentos desde noviembre, en el mes y en la semana

El Tablero ya muestra totales por periodo. La ayuda en alimentos no se puede sumar por día: el mismo lugar sale en varias notas. El otro equipo
definió para estos casos el campo `periodos` (PR 234). Las hectáreas inundadas no cambian: son una foto, y en cada periodo vale la última.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla anterior que toca: la regla se midió con notas de diciembre y falló con otras. Al leer noviembre entero apareció una nota sobre la visita del papa | `test_lo_que_no_es_comida_para_afectados_no_cuenta` |
| R1 | Meta: lugares distintos en cada periodo, y decir desde cuándo se sabe. Roles: DOM, QRE y DAT | `test_en_cada_periodo_se_cuentan_otra_vez_los_lugares_leidos_a_mano` |
| R2 | Las cuatro búsquedas traen entre 23 y 25 notas. La que menos atrás llega, el 20 de octubre: hoy cubren noviembre, y dentro de unas semanas ya no | `test_la_historia_empieza_donde_llegan_las_cuatro_busquedas` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_alimentos.py`: `_recuerda` y `_periodo` | `test_lo_que_la_busqueda_ya_no_trae_sale_de_la_memoria` |
| R6 | Doce errores puestos a mano: la prueba vio once, y para el otro (tomar la búsqueda que llega más atrás) se agregó una | La de R2 |
| R7 | Sin memoria, o si pasaron días sin leer, el valor lleva `minimo` y `desde` dice el primer día que se conoce | `test_sin_memoria_o_con_un_hueco_es_un_minimo_y_dice_desde_cuando` |
| R8 | Informe en el PR. No lo revisó ningún rol aparte: lo escribió y lo probó el mismo agente | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Una serie por día y que la pantalla sume | Un lugar con cuatro notas contaría cuatro veces |
| Pedir más hojas de la búsqueda | Más pedidos en cada corrida, y la búsqueda no las da siempre |
| **Guardar en la memoria el día y los lugares de cada nota** | Elegida. Son unas decenas de notas por temporada |

1. Un error de la regla se quedaría guardado. Fixed: lo que alguna búsqueda todavía trae se vuelve a leer en cada corrida (`test_una_nota_que_otra_busqueda_todavia_trae_se_vuelve_a_leer`). Lo que ya no trae ninguna queda como se leyó: trade-off T530.
2. Si se pierde la memoria, el total bajaría sin que nadie retirara ayuda. Trade-off T530.
3. La cifra de hoy cuenta 30 días y el mes son 28. Trade-off T531.
4. Una nota sobre un consejo contaba como ayuda. Fixed: las frases que recomiendan algo no cuentan. No cambió ninguna de las 174 notas apartadas.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T530 | Se guardan el día y los lugares de cada nota, no su texto. Sin esa memoria se publica un mínimo con su fecha | El total puede bajar; se lee «al menos». Un arreglo de la regla no corrige las notas que ninguna búsqueda trae ya |
| T531 | La cifra de hoy sigue en 30 días | Dos cifras parecidas con ventanas de 30 y 28 días |
