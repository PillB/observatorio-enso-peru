# Lo que llega a Lima de huevos, leche, fideos y plátano, con los dos últimos días completos

La foto del 30 de diciembre se tomó cuando el SIEA aún no terminaba de cargar el 28 y el 29. Tres alimentos del Mercado de Productores de Santa Anita y el
plátano quedaron por debajo de lo real. Diciembre, del 1 al 29, frente a los mismos días:

| Alimento | Mes: decía | Mes: es | Año: decía | Año: es |
|---|---|---|---|---|
| Huevos | +5,2 % | +17,0 % | +9,1 % | +21,3 % |
| Leche | +4,2 % | +14,6 % | −34,9 % | −28,4 % |
| Fideos | +4,4 % | +12,2 % | −25,9 % | −20,4 % |
| Plátano | −3,5 % | −1,6 % | −8,9 % | −7,0 % |

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Es el mismo problema de #580 (un mercado sin reporte cuenta como cero), en otro archivo. #580 no toca `precios.json` y lo dice | `test_lo_que_llega_a_lima_es_la_suma_de_sus_dias` |
| R1 | Las 18 cifras de «Llega a Lima» tienen que ser la suma de sus días. Con el archivo anterior fallan estas cuatro y ninguna más | `test_lo_que_llega_a_lima_es_la_suma_de_sus_dias` |
| R2 | Toneladas por día del [tablero del SIEA](https://app.powerbi.com/view?r=eyJrIjoiNzlmYjZjNjAtMDgxNi00Mzg0LTlkM2QtMjFmOTdhY2MwZWQ3IiwidCI6IjdmMDg0NjI3LTdmNDAtNDg3OS04OTE3LTk0Yjg2ZmQzNWYzZiJ9), leídas el 31 de diciembre: diciembre y noviembre de 2026 y diciembre de 2025 | `test_la_lectura_trae_cada_alimento_y_cada_dia_del_corte` |
| R3 | Cortar el mes en el 27 evitaba la lectura a medias, pero dejaba fuera dos días que ya están completos. Renovar toda la foto cambiaba precios que nadie pidió revisar. Se corrigen solo las cuatro cifras | `test_lo_que_llega_a_lima_es_la_suma_de_sus_dias` |
| R4 | Que falte un alimento en la lectura, que un mes traiga menos días que el corte, que otra cifra también estuviera a medias | `test_la_lectura_trae_cada_alimento_y_cada_dia_del_corte` |
| R5 | Cambian toneladas, mes y año de los cuatro, y el origen del plátano. No cambia ningún precio | `test_la_foto_no_lleva_lo_que_no_es_publico` |
| R6 | Mutación: volver huevos a +5,2 % hace fallar su caso; cortar la suma en el 28 hace fallar los 18 | `test_lo_que_llega_a_lima_es_la_suma_de_sus_dias` |
| R7 | Si otra lectura a medias entra a `precios.json`, ya no cuadra con sus días y la prueba la detiene. Con otro corte hay que traer también los días | `test_la_lectura_trae_cada_alimento_y_cada_dia_del_corte` |
| R8 | La foto sigue siendo del 30 de diciembre y vence el 7 de enero: aquí no se renueva. Sin prueba: es un aviso | no test: es el estado de la foto |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Que la nueva lectura también esté a medias | Fixed: el 31 de diciembre los cinco mercados traen sus productos habituales el 28 y el 29; el corte queda en el 29. `test_la_lectura_trae_cada_alimento_y_cada_dia_del_corte` |
| Que haya más cifras a medias en la misma columna | Fixed: se rehacen las 18 y solo fallaban cuatro. `test_lo_que_llega_a_lima_es_la_suma_de_sus_dias` |
| Que la prueba copie la cuenta del programa | Does not apply: suma toneladas por día; la foto sale de totales por mes y departamento |
| Que cambie un precio sin querer | Does not apply: en `precios.json` solo cambian los cuatro bloques `lima` |
| Que «Última semana» y «Cuatro semanas» sigan mal | Does not apply: salen de `periodos.json`, que corrige #580 |
