# 2026-12-28 · Tablero: de quién es el atraso de cada fuente

El 28 de diciembre la ventana «Fuentes de afuera» mostraba nueve filas «Atrasada» y una «Sin dato», sin decir por qué.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se abrió cada fuente en su origen. **Quebradas (5 filas):** el SENAMHI todavía daba el aviso del 27 y publicó el del 28 después de las 14:35; un solo atraso se mostraba cinco veces. **Vías:** el reporte de la mañana del MTC no había salido a las 14:46, y el nocturno no se leía (lo agregó el PR 293). **CDC (3):** la página no enlaza nada después de la semana 48. **Defunciones:** falta actualizar nuestro equipo en el Perú. Causa común: «Atrasada» juntaba tres causas con tres responsables, y nadie se enteraba si no abría la ventana. De paso se halló que el aviso de quebradas del 28 hizo pasar el documento de 900 kB y eso quitó de golpe los 650 distritos del aviso de lluvia | `test_las_fuentes_del_28_de_diciembre` |
| R1 | Meta: cada fuente atrasada dice de quién es el atraso y cuándo debía salir lo siguiente; un atraso es una fila; y nos llega un aviso sin abrir la ventana. Ningún plazo se amplía | `test_el_documento_dice_la_causa_y_no_cambia_el_plazo` |
| R2 | Los ritmos se midieron con la fecha de subida de las ediciones anteriores ([externo.md](../tablero/externo.md), «Fuentes atrasadas»), no con lo que la institución anuncia | |
| R3 | Rutas: ampliar los plazos (esconde el atraso, descartada), un calendario escrito a mano por fuente (se olvida) o un ritmo por fuente más el último dato (elegida) | |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_ritmo.py`, `tablero-fuentes.cjs`, `fuentes.js`, el recorte por provincias de `externo.py` y el cotejo de leptospirosis con la página del CDC | `test_tablero_externo_ritmo.py`, `tablero-fuentes.test.mjs`, `tablero-listas.test.mjs` |
| R6 | 25 mutaciones; todas hacen fallar una prueba | Las mismas |
| R7 | Se simuló: feriados fijos y Semana Santa, fin de año, una semana que cruza el año, una página que cambió de forma, una edición nueva que no se entiende, una falla que vuelve y se repite, ninguna fuente respondiendo, y 1.200 y 1.800 distritos con aviso de quebradas | `test_en_semana_santa_vence_antes_de_que_toque_el_siguiente`, `test_con_quebradas_en_todo_el_pais_ninguna_sede_se_queda_sin_aviso` |
| R8 | Una lectura en vivo a las 14:46 dio las causas de arriba, y la ventana se vio en Chromium a 1366 × 768 y a 390 px. Ahí la tabla se desplaza de lado, igual que antes | Sin prueba: es un informe |

## Decision red team

**Decir «la institución no publicó» desde el robot.** Alternativas: decir solo «Atrasada» (lo de antes) o pedirle a una persona que lo confirme.

1. La institución sí publicó, en otra página. Trade-off T240; la frase dice «en la página que leemos» y la incidencia pide abrir el enlace.
2. Fue nuestro lector el que no entendió la edición nueva. Fixed: `test_lo_que_no_pudimos_leer_no_se_le_achaca_a_la_institucion`.
3. La edición salió y nuestra bajada diaria no corrió. Fixed: `test_leptospirosis_mira_si_ya_salio_otra_edicion`.
4. Es feriado y nadie debía publicar. Fixed: `test_el_mercado_no_se_espera_en_feriados`. Los días no laborables decretados: Trade-off T241.
5. El dato venció con la pantalla abierta y el robot no tiene la culpa ni lo sabe. Fixed: lo calcula la pantalla, «fuentes: la que vence con la pantalla abierta lo dice…».

**Una sola incidencia que se reescribe.** Alternativas: una por fuente (diez avisos por una mañana mala) o solo el registro de la corrida (nadie lo lee).

1. Una fuente que falla una hora abriría y cerraría todo el día. Fixed: `test_una_falla_se_avisa_a_las_tres_horas_y_se_olvida_al_volver`.
2. Reescribir no notifica a nadie. Fixed: comenta cuando se suma una fuente, «una sola incidencia: se abre, calla si nada cambia…».
3. El texto de una página de afuera podría mencionar a alguien o romper la marca. Fixed: «lo que escribe una página de afuera…».
4. Si el paso falla, detendría el envío. Fixed: `test_las_fuentes_atrasadas_se_avisan_con_lo_que_dejo_el_lector`.
5. Si `tablero.yml` no corre, tampoco avisa. Does not apply: de eso avisa `watchdog.yml` con `tablero-vigila.cjs`.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T240 | 2026-12-28 | Una fuente se da por no publicada si su página respondió, se leyó y no trae nada más nuevo | Si la institución publica en otra dirección, el tablero le achaca un atraso que es nuestro | No hay cómo ver una página que no se conoce. La frase dice «en la página que leemos» y la incidencia pide abrir el enlace | Si una incidencia muestra que la edición estaba en otra página |
| T241 | 2026-12-28 | El calendario de feriados trae los nacionales de ley, no los días no laborables que el Gobierno decreta cada año | En esos días el aviso de atraso del boletín del mercado puede adelantarse un día | Se decretan con poca anticipación y habría que copiarlos a mano cada año; una lista olvidada falla sin que se note | Si un aviso se adelanta dos veces en un año |
