# 2026-12-30 · Los cortes de luz, en grande como los de agua

El equipo pidió que los cortes de luz se lean como los de agua, porque también son un servicio esencial. Antes iban en un renglón, junto a Alimentos y Papa.

## Medidas

Documento real del 29 de diciembre (`externo-20261229.json.gz`). Píxeles que se pasa la pantalla, en Chromium:

| Pantalla | Antes | Dos renglones (elegida) | Los tres números en uno |
|---|---|---|---|
| 1366 × 768, «Hoy», letra ancha | 31 | 11 | 19 |
| 1366 × 768, «Desde el 1 nov», letra ancha | 0 | 0 | 7 |
| 1366 × 600, «Hoy» | 0 | 0 | 19 |
| 1366 × 600, «Desde el 1 nov» | 0 | 0 | 8; con letra ancha, 11 |
| Sala, los dos periodos, las dos letras | 0 | 0 | 0 |

«Panel de control» y «Prensa» entran en las mismas pantallas con la elegida.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La luz fue un renglón para que la pantalla no creciera; eso sigue mandando | `test_con_un_dia_de_verdad_la_pantalla_entra_en_cada_periodo` |
| R1 | Meta: luz con cifra, nombre, retorno y hora, sin que ninguna pantalla se pase más que antes. Roles: UX, DOM y QRE | `test_la_luz_en_grande_entra_en_la_sala_con_un_dia_de_verdad` |
| R2 | Una de cada cuatro fallas nunca recibe hora de retorno, y otras ya la anuncian: se dice «aún sin retorno», que vale para las dos | `tablero-cinco-temas.test.mjs` |
| R3 | Dos distribuciones dibujadas y medidas; arriba | Las medidas |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `temas.js`, `temas-vista.js`, `periodo-temas.js`, `tablero.css` | `tablero-cinco-temas.test.mjs`, `tablero-periodo.test.mjs` |
| R6 | La primera versión se pasaba 15 px a 1366 × 600 y 24 en la sala; solo se vio con el documento real y la letra ancha | Las dos pruebas de pantalla de arriba |
| R7 | Con 0, sin dato y con copia: ningún caso se pasa más que hoy | `tablero-cinco-temas.test.mjs` |
| R8 | La revisión de pillb1 pidió dos ajustes: que en ventanas bajas se lea que el gas está en emergencia, y que en la sala Alimentos y Papa vayan juntos. Hechos y medidos otra vez, sobre `main` con #481 | `test_la_luz_en_grande_entra_en_la_sala_con_un_dia_de_verdad`, `tablero-cinco-temas.test.mjs` |
| R8, revisión automática | Diez hallazgos, todos ciertos. Con 0 cortes nuevos se callaban los de antes que siguen sin retorno; un precio atrasado pasaba por actual en ventanas bajas; «sin hora de retorno» era falso para los cortes que ya la anuncian; un dato vencido se llamaba copia; la ventana de la luz no decía por qué es un mínimo; la versión corta salía también en pantallas altas; en la sala, los registros se llamaban cortes; el cambio no decía con qué se compara; y al abrir el tema salía dos veces | `test_un_precio_atrasado_lo_dice_en_cualquier_pantalla`, `test_la_ventana_de_la_luz_dice_por_que_no_es_de_hoy`, `test_la_ventana_de_la_luz_dice_por_que_es_un_minimo`, `test_en_una_pantalla_alta_los_renglones_tambien_dicen_cuanto_cambio`, `test_al_abrir_el_tema_el_cambio_de_la_luz_sale_una_vez`, `tablero-cinco-temas.test.mjs` |
| R8, CI | «Sin retorno confirmado» partía en dos renglones: 7 px más con la letra ancha, y en la imagen de la CI la pantalla se pasaba 5. Se volvió a «aún sin retorno», la frase que ya usaba el Tablero | `test_lo_que_sigue_sin_retorno_va_en_un_renglon_con_la_letra_ancha`; falla con la frase larga |

## Decision red team

### D1 — Dos renglones, con Alimentos y Papa en la media fila vacía

Alternativas: los tres números en un renglón, descartada porque a 1366 × 600 se pasa 19 px; dejar luz en un renglón en ventanas bajas, descartada porque muchas portátiles quedan en ese alto y ahí no cambiaría nada.

1. La tarjeta crece. Fixed: a 1366 × 768 crece 4 px como mucho, y con letra ancha baja 20; a 1366 × 600 y en la sala mide menos que antes.
2. Se pierde Alimentos, Papa o Energía. Fixed: siguen a la vista en todos los tamaños. En ventanas bajas van en su versión corta: compensación T740.
3. Con dos o cuatro cifras no hay media fila. Fixed: van debajo, como siempre (prueba de la media fila).
4. «0, al menos» o «s/d, al menos» no dicen nada. Fixed: 0 dice «registrados», y sin dato va sin esa frase.
5. Sin color parece que está bien. Trade-off T741.

## Compensaciones

- **T740.** Hasta 680 px de alto, «el kilo, +76 % en 4 sem» queda en su ventana y no en la tarjeta. «Energía: Suministro de gas natural en emergencia» dice «Gas en emergencia».
- **T741.** Luz no tiene semáforo: el equipo no ha acordado un corte, y uno inventado diría más de lo que se sabe. Su ventana lo dice.
- **T742.** Una falla que dejó muchos registros se dice sin su día («65 de una falla»); el día está en la ventana.
