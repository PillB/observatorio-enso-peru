# 2027-01-01 · «Cuánto texto» vale en todo el Tablero

**Pedido.** Que el control «Cuánto texto» decida cuánto se lee en cada indicador, mapa, gráfico, página y ventana, con tres a cinco niveles, y no solo en las tarjetas.

**Qué pasaba.** El control (#591) solo armaba el texto de las tarjetas de «Cómo amaneció». De los 237 textos que explican algo en el Tablero, ninguno de los demás lo obedecía.

**Qué cambia.** Cada texto que explica dice desde qué nivel se ve, con `data-desde` en su propio elemento, y una regla de estilo esconde lo demás.

| `data-desde` | Se ve desde | Qué va ahí |
|---|---|---|
| 1 | «Esencial», o sea siempre | Fecha, fuente, unidad, «sin dato», «provisional», «no oficial» junto a lo nuestro, el crédito que pide una licencia |
| 2 | «Breve» | Un renglón para leer una cifra o un mapa |
| 3 | «Completo», el de siempre | Definiciones, qué significa y cómo se calcula |
| 4 | «Con detalle» | Qué muestra cada mapa. También abre los métodos plegados (`details[data-metodo]`) |

Una frase dentro de un párrafo puede ir en `<span data-desde="3">`. En el globo y en las ventanas, el nivel de cada fila lo da su pregunta (`filas-explica.js`). Las páginas
sin «Personalizar» llevan el control arriba. Una ventana que esconde algo tiene «Ver todo el texto». En papel y en la sala va siempre el nivel de siempre.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Inventario de los textos del Tablero con un programa que lee las plantillas; 237 sin nivel | La red de R4 sale de ese programa |
| R1 | Meta: con «Esencial» no queda a la vista ninguna frase que explique, en trece páginas, en portátil y teléfono. Roles: UXA, DOM, DSV y QRE | `test_cada_pagina_obedece_los_cuatro_niveles` |
| R2 | [NN/g, revelado progresivo](https://www.nngroup.com/articles/progressive-disclosure/): lo secundario se esconde y queda a un toque. [WCAG 2.2, 1.4.13](https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus) para el globo | `test_una_ventana_con_poco_texto_ofrece_verlo_todo_y_la_siguiente_vuelve_a_lo_elegido` |
| R3 | Otras rutas, en la revisión de abajo | Sin prueba: es la comparación que decide |
| R4 | Un texto nuevo sin nivel hace fallar la suite y dice en qué archivo y línea está | `test_ningun_texto_que_explica_se_escapa_del_control`, `test_con_esencial_solo_se_queda_lo_corto` |
| R5 | `texto-en-pagina.js`, `filas-explica.js`, las reglas en `tablero-lectura.css` y `data-desde` en las plantillas | `test_una_pagina_sin_personalizar_lleva_su_control_y_el_nivel_sigue_en_las_demas`, `tablero-texto.test.mjs` |
| R6 | Siete daños a propósito: quitar un `data-desde`, ponerle nivel 1 a una frase larga, apagar la regla de «Breve», no cerrar lo que abrió «Ver todo», no abrir los métodos, desconectar el control y dejar vacía una explicación. Cada uno hace fallar una prueba | Las de arriba |
| R7 | Lo guardado no cambia de forma. Quien no toca el control ve lo mismo que antes: nada de nivel 3 se esconde | `test_en_papel_y_en_la_sala_va_el_texto_de_siempre` |
| R8 | Lo que no se resuelve aquí, en Queda | Sin prueba: es lo que falta |

## Decision red team

La decisión: el nivel va en cada texto y lo aplica el estilo, no el programa que arma la página.

Otras rutas:

- Armar cada página cuatro veces, como las tarjetas: más corto de leer en el navegador, pero cada pantalla tendría su propia regla y cambiar de nivel la volvería a dibujar, con lo que se pierde el foco y lo escrito.
- Cortar los textos con puntos suspensivos: una frase a medias puede decir lo contrario.
- Un control distinto en cada página: nadie lo movería en trece lugares.

Cómo podría estar mal:

1. Con poco texto se calla algo que cambia la cifra. Fixed: «sin dato», la fecha, la fuente y «provisional» son de nivel 1, y la explicación nunca sale vacía, `tablero-texto.test.mjs`.
2. Alguien agrega un texto y olvida su nivel. Fixed: `test_ningun_texto_que_explica_se_escapa_del_control`.
3. Para pasar la prueba, alguien pone nivel 1 a todo. Fixed: `test_con_esencial_solo_se_queda_lo_corto`.
4. Se imprime un informe sin sus notas. Fixed: en papel va el texto de siempre, `test_en_papel_y_en_la_sala_va_el_texto_de_siempre`.
5. Una ventana queda sin su explicación justo para quien la abrió para leerla. Trade-off T1861.
6. Lo escondido se descarga igual. Trade-off T1862.
7. La red no ve un texto que llega entero en una variable. Trade-off T1863.
8. Con «Esencial» el mapa callaba qué peligro no se pudo leer («Falta: posible huaico y ríos.»), y parecía completo. Fixed: cada capa separa
   `nota` (lo que falta, siempre a la vista) de `explica` (desde «Breve»), `test_con_esencial_el_mapa_sigue_diciendo_lo_que_falta`.
9. Un plegable se abría vacío con poco texto. Fixed: lo plegado que la persona abre se lee entero; el que llega abierto lleva `data-abierto`
   y obedece el control, `test_lo_plegado_que_se_abre_se_lee_con_poco_texto`.
10. Con poco texto no se distinguía lo nuestro de un aviso oficial. Fixed: «no oficial» va siempre a la vista y el resto de la frase espera su nivel,
   `test_ninguna_frase_que_dice_no_oficial_espera_mas_texto` y `test_con_esencial_lo_nuestro_sigue_diciendo_que_no_es_oficial`.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T1861 | Las ventanas también obedecen el control, con «Ver todo el texto» al final | Un toque más para quien quiere leerlo todo una sola vez | Se pidió para toda ventana, y el botón no cambia lo elegido |
| T1862 | El texto escondido sigue en la página | Unos kilobytes que no se ven | Cambiar de nivel es inmediato y no pierde el foco ni lo escrito |
| T1863 | La red del código mira frases fijas de 60 letras o más; las que llegan en una variable las mira la del navegador, en trece páginas | Una ventana poco usada podría traer una frase sin nivel | Revisar cada ventana en cada nivel tardaría más que toda la suite de hoy |

**Queda.** Nadie lo probó con un lector de pantalla de verdad ni con personas.
