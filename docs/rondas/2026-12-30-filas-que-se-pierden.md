# 2026-12-30 · Dos estaciones de río salieron del tablero y nadie lo supo

**Pedido.** Validar los datos todos los días para detectar errores, filas y registros que se pierden.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se repasaron las 41 lecturas del tablero del 29 y el 30 de diciembre, de la memoria del robot. Salieron 6 filas fijas: dos estaciones de río, y las camas de UCI y de dengue de dos departamentos cuyos hospitales no declararon. Ninguna dejó aviso ni hueco. Ya se detectaba una fila que llega y no se lee, no una que deja de llegar | `test_en_dos_dias_de_verdad_avisa_las_seis_filas_que_se_perdieron_y_ninguna_mas` |
| R1 | Meta: que una fila fija perdida se vea «s/d» en esa misma lectura y se avise esa tarde con su nombre, sin avisar de los hechos que terminan. Puertas G2 y G6. Roles QRE, DOM | `test_la_estacion_que_salio_a_las_10_30_se_avisa_esa_tarde` |
| R2 | El manual de control de calidad en tiempo real de la NOAA pide comprobar que el dato llegó cuando debía, marcar en vez de borrar, y fijar los umbrales con la historia local, no a ojo ([QARTOD, nivel del agua](https://cdn.ioos.noaa.gov/media/2021/04/QARTOD_WaterLevelManual_Update_V2.1_Final.pdf)). Los umbrales salen de las 41 lecturas y de las copias de `data-archive` desde octubre | El repaso guardado en `python/tests/fixtures/tablero/censo/` |
| R3 | Abajo, en «Rutas comparadas» | El mismo repaso |
| R4 | Siete formas de fallar, abajo | Abajo |
| R5 | `ext_censo.py` compara; `externo.py` agrega los huecos y el reporte; `tablero-fuentes.cjs` los suma a la incidencia que ya existe | `test_la_corrida_deja_en_el_reporte_lo_que_lee_la_incidencia`, `una fila perdida en una fuente al día abre la incidencia, dice cuál y qué hacer` |
| R6 | 25 mutaciones a mano en `ext_censo.py` y `externo.py`. La primera vuelta dejó vivas 4: una misma fecha contada como retroceso, el orden de dos pérdidas, el reporte sin la lista y una equivalente. Se agregaron tres pruebas y queda la equivalente | `test_una_fuente_diaria_leida_varias_veces_con_la_misma_fecha_no_retrocede` |
| R7 | Se simuló que el SENAMHI retira una fila y corrige su total, en estaciones y embalses: antes pasaba callado en 7 de 8 casos y ahora en ninguno. También fuente caída, copia vieja, memoria rota y cambio de código | `test_si_la_capa_llega_entera_con_una_fila_menos_se_dice_cual` |
| R8 | Falta ver una semana de lecturas en `main`: el repaso cubre dos días | no test: es una revisión de la incidencia ya en marcha |

## Rutas comparadas

| Ruta | Pérdidas reales que ve en el repaso | Avisos falsos | Por qué sí o por qué no |
|---|---|---|---|
| Avisar si una fuente trae menos filas que antes | 6 de 6 | Más de 30 en dos días | Cada corte de agua o aviso que termina baja la cuenta |
| Avisar si baja más de un porcentaje | 0 de 6 | Con 80 %, uno por cada aviso de quebradas que termina de golpe | De octubre a diciembre esa capa bajó hasta 86 % de un día a otro, con razón. Una estación de 142 no llega al 1 % |
| Anotar a mano las filas que cada fuente debe traer | 6 de 6 | 0 | Hay que actualizar la lista con cada indicador nuevo, y el que se olvida pasa callado |
| **Comparar fila por fila y anotar solo las familias que terminan solas** | **6 de 6** | **0** | Elegida. La familia que se olvida hace un aviso falso, no un silencio |
| Compararlo una vez al día, aparte | 6 de 6 | 0 | Un día tarde, y el tablero seguiría sin decirlo |

## Decision red team

1. Una capa a medio cargar vuelve entera en la lectura siguiente y avisa de más. Fixed: se ve «s/d» de inmediato y se avisa a las tres horas, `test_la_fila_que_falta_sale_sin_dato_con_su_motivo_y_se_avisa_a_las_tres_horas`.
2. La fuente retira una estación para siempre y la incidencia no se cierra nunca. Fixed: `test_si_vuelve_se_olvida_y_a_los_siete_dias_se_da_por_retirada`.
3. La fuente se cae y sus 141 estaciones se cuentan como perdidas. Fixed: `test_una_fuente_caida_no_son_filas_perdidas_y_lo_perdido_sigue_a_la_vista`.
4. Quitamos un indicador y se avisa como pérdida, como habría pasado con `vias-crecida` el 29 de diciembre. Fixed: `test_lo_que_quita_nuestro_codigo_no_se_avisa_y_lo_que_quita_la_fuente_si`.
5. La revisión falla y la incidencia se cierra diciendo que todo volvió. Fixed: `si las filas no se pudieron revisar, la incidencia no se cierra`.
6. El Callao cuenta las estaciones del Rímac, que son de Lima: la suma pasaría al país. Fixed: `test_el_pais_contra_la_suma_de_sus_departamentos`.
7. Una fila que solo entra en una cuenta, como una estación de lluvia, se pierde sin nombre. Gap: T1013.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T1011 | 2026-12-30 | Avisar a las 3 horas | Una pérdida se avisa dos o tres lecturas tarde | En pantalla se ve desde la primera, y una capa a medias suele volver en la siguiente | Con una semana de lecturas |
| T1012 | 2026-12-30 | A los 7 días la fila se da por retirada | Si nadie miró la incidencia, la pérdida deja de verse | Una estación retirada dejaría un «s/d» para siempre | Si una fila vuelve después de 7 días |
| T1013 | 2026-12-30 | No se vigila la fila que solo entra en una cuenta | Una estación de lluvia menos baja el denominador sin decir cuál | Ese denominador ya cambia solo, porque cuenta las que están al día | Si se lista cada estación de lluvia |
| T1014 | 2026-12-30 | No se retiene una baja grande | Si una capa de avisos llega casi vacía por error, el tablero lo muestra hasta la lectura siguiente | Retenerla dejaría encendidos avisos que ya no rigen. La capa vacía ya se rechaza o se vuelve a pedir en sus lectores | Si una capa de avisos vuelve a llegar a medias |
| T1015 | 2026-12-30 | Una familia entera que desaparece con un cambio de código no se avisa | Si la fuente la quita en esa misma lectura, solo queda en el registro | Pasa una vez por unión, y cada indicador grande sin dato ya se avisa aparte | Si ocurre |
