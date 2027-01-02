# 2026-12-31 · Los indicadores de alimentos entran a la página de umbrales de los expertos

**Pedido.** Que la página de umbrales tenga los indicadores nuevos del subtema «Alimentos», con sus umbrales y con el mismo formato y estilo de las otras fichas.

**Qué entra.** 25 fichas en el tema alimentario (de 134 a 159): 7 semanales de los precios y el ingreso a Lima, 4 mensuales del Banco Central y el INEI, 4 de siembras, 2 de cultivos dañados,
5 de riesgo por el clima y 3 reglas. No entran el alza de los alimentos ni la inseguridad alimentaria, que ya estaban, ni el sueldo mínimo: es un monto fijado por ley y un corte no dice nada.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Causa: la página de alimentos nació después que la de umbrales, y nada compara sus indicadores | `la página publicada trae las fichas de alimentos tal como salen de sus archivos` |
| R1 | Meta: cada ficha con definición, reporte exacto, valor de hoy, nivel y cambio con sustento; las 134 de antes, idénticas | `cada ficha de alimentos dice de dónde sale y qué discutir, y su color usa los mismos cortes que su nivel propuesto` |
| R2 | Fuentes: OCHA (10 % al mes es un alza alta de la canasta para el PMA), guía CARI del PMA (50 y 65 % del gasto en comida), ALPS, FAO 2.c.1, y los reportes de siembras 3, 6, 7 y 8 del MIDAGRI | `test_umbrales_enlaces.py`; los 16 enlaces que usan estas fichas abren y dicen su cifra |
| R3 | Rutas de cada decisión, abajo | las mismas |
| R4 | Abajo, «Decision red team» | las mismas |
| R5 | `tools/alimentos_historia.py`, `historia-alimentos.mjs`, `alimentos.mjs`, `pon-alimentos.mjs` y 25 propuestas en `propuestas.mjs` | `tablero-umbrales.test.mjs` (22) y `test_tablero_alimentos_periodos.py` |
| R6 | 16 mutaciones, cada una hace fallar una prueba. Los 134 umbrales de antes y los archivos del Tablero salen iguales, byte por byte | `prueba-pagina.mjs`: 159 fichas en computadora y teléfono, dos pestañas y pasar el archivo a otro navegador, sin fallas |
| R7 | Visto con ojos: tres marcas tapaban la cifra que señalaban, y 15 fichas decían «el Tablero no muestra este indicador», que es falso. Corregidos | capturas antes y después |
| R8 | Este registro y el instructivo en `docs/tablero/umbrales/README.md`. Sin revisar por DOM, QRE ni UXA | Sin prueba: es documentación |

## Decision red team

**De dónde sale la historia de los números semanales.** Rutas: esperar a juntar semanas (meses sin umbral), usar la serie de un solo alimento (no es lo que mide la ficha) o rehacer el cuadro de cada semana desde 2024 con
el código de la página. Se eligió rehacerlo: 112 semanas.

1. Una semana pasada mira días que vinieron después. Fixed: `test_una_semana_de_la_historia_no_mira_los_dias_que_vinieron_despues`.
2. La cuenta de aquí se separa de la de la página. Fixed: usa su mismo código, y no una copia.
3. Los departamentos que informan cambian, y el costo en soles salta sin que suban los precios. Fixed: esa ficha va sin color y lo dice; el color va en el alza.
4. Navidad baja el ingreso a Lima y parece escasez. Trade-off T820.
5. Dos años son pocos para quitar la estación. Trade-off T821.

**El corte de las siembras.** Rutas: 10 y 20 % por juicio nuestro, o los colores que el MIDAGRI ya pone en cada reporte. Se eligió lo segundo: 28 cultivos en cuatro reportes.

1. El ministerio no publica sus números, y parecería que sí. Fixed: el sustento dice que son lectura nuestra.
2. Cada cultivo tiene su propio rango. Trade-off T822.
3. Los colores cambian en otro reporte. Gap: nadie los vuelve a leer solo.
4. El acumulado de setiembre se confunde con el mes. Fixed: la nota de la ficha lo aclara.
5. El reporte se corrige después. Does not apply: el enlace es a un número fijo del reporte, y la revisión semanal busca la cifra en él.

| N.º | Fecha | Qué se acepta | Qué cuesta | Por qué | Cuándo se revisa |
|---|---|---|---|---|---|
| T820 | 2026-12-31 | El ingreso a Lima no descuenta feriados | La semana de Navidad sale en ámbar o rojo aunque no falte comida | Dos Navidades no bastan para medir cuánto baja siempre | Con la historia desde 2019 |
| T821 | 2026-12-31 | Los niveles por historia usan 112 semanas y no quitan la estación | Un alza de todos los años puede parecer rara | La FAO pide 5 años; el SIEA los tiene, pero bajarlos no cabía en este pedido | Si los expertos eligen el ALPS o el 2.c.1 |
| T822 | 2026-12-31 | Un solo corte, −7 y −12 %, para todos los cultivos | El maíz amiláceo con −6,8 % era ámbar para el MIDAGRI y aquí es verde | Es el único caso de 28 que no coincide | Si el ministerio comparte sus rangos |
| T823 | 2026-12-31 | 50 y 65 % se aplican a un sueldo, y la guía habla del gasto del hogar | El sueldo mínimo sale siempre en rojo | No hay un gasto del hogar cada mes, y la ficha lo dice | Si los expertos dan otro corte |
| T824 | 2026-12-31 | Las fichas llevan una foto al 30 de diciembre | El Tablero sigue y la página de los expertos no | Quien revisa necesita que el número no cambie mientras decide | En la próxima actualización de la página |

**Queda.** Gap: las fichas del SIEA y del SENAMHI no tienen captura, porque sus visores no muestran la cuenta. Gap: el riesgo de cultivos y las hectáreas dañadas tienen una sola lectura.

**Después, el mismo día.** El hilo de alimentos halló que el 30 de diciembre un mercado de Lima no había reportado y seis alimentos contaban como 0 toneladas (#580). La foto se rehízo con ese código: cambian
«Alimentos que llegan menos» y el ingreso en los periodos que terminan el 30, y 7 de las 112 semanas. Ningún nivel cambia; en «Alimentos que llegan menos», el cambio alto baja de 60 a 50 % en un mes y de 40 a 30 % en un año. `tools/alimentos_historia.py` funciona con `main` y con la #580:
`test_un_mercado_que_no_reporto_el_sabado_cuenta_hasta_su_ultimo_dia_y_no_como_cero`. Además, dos fichas de antes decían que el Tablero no las muestra, y la página de alimentos sí las muestra.

**El 1 de enero.** El precio al por mayor en Lima pasa a promediarse con las toneladas de cada variedad en 2025 (#603), y la foto se rehízo con ese código, con los datos hasta el 30 de diciembre. En «La mayor alza al por mayor
en Lima» cambian las cifras de los cuatro periodos, los cortes de nivel (de 66 y 96 % a 73 y 99 %) y el cambio medio en un año (de 30 a 40 puntos). En las otras fichas se mueven algunas cifras de «Último mes» y de «Hoy», porque el
código de ahora junta dos días más, y ningún corte: `cada ficha de alimentos dice de dónde sale y qué discutir, y su color usa los mismos cortes que su nivel propuesto`.
