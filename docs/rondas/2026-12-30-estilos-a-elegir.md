# Cinco estilos a elegir, en claro y en oscuro

Pedido del propietario del 29 y 30 de diciembre de 2026: alternativas de estilo, cada una en claro y en oscuro, con el contraste medido, y que se
queden en «Personalizar» para que cada persona elija. El de siempre sigue siendo el que se ve al abrir.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El propietario pidió cinco estilos, en claro y en oscuro, con el contraste medido, y que cada persona elija el suyo en «Personalizar» | `test_se_elige_en_personalizar_queda_al_volver_y_se_quita` |
| R1 | Que cada directivo lea el Tablero como le resulte más cómodo sin que cambie ningún dato. Papeles: UXA y accesibilidad | La misma: el texto de la pantalla no cambia |
| R2 | Los estilos de la vista previa no bastaban: con los datos del 29 de diciembre, 30 de 144 pruebas fallaban | `test_con_un_dia_de_verdad_entra_entero_en_cada_estilo` |
| R3 | 1: una página por estilo (se desactualizan). 2: solo colores (no se distinguen). Elegida 3: una hoja aparte bajo un atributo de la página, sin tocar la de siempre | `test_la_lista_y_la_hoja_tienen_los_mismos_estilos` |
| R4 | Qué podía fallar: letra ilegible en algún estado, pantalla que no entra, mezcla de claro y oscuro, papel, sala | `test_se_lee_en_cada_estilo`, `test_en_la_sala_entra_y_se_lee_de_lejos_en_cada_estilo` |
| R5 | `estilos.js`, `tablero-estilos.css` y dos campos en la vista guardada | `lo que va en la página según el estilo…`, en `tablero-personal.test.mjs` |
| R6 | Se corrigieron un botón ilegible en «Señal», contornos débiles del mapa en tres estilos, la sombra al pie de las listas, que tapaba el último renglón también en el estilo de siempre, y hasta 53 píxeles de alto | `test_el_mapa_y_el_foco_se_distinguen_en_cada_estilo`, `test_el_renglon_de_lo_que_no_se_ve_se_lee_en_cada_estilo`, `test_la_sombra_del_pie_no_tapa_ningun_renglon_entero` |
| R7 | T610 a T615 | Las de arriba |
| R8 | Falta medir en Safari y Firefox, y aplicar los estilos a la pantalla de alimentos cuando exista | Sin prueba: esa pantalla todavía no existe |

## Qué cambió

* «Personalizar» tiene un grupo nuevo, «Aspecto»: De siempre, Informe, Prensa, Panel de control, Señal y Fichas, y Claro, Oscuro o Según el equipo.
* Un estilo cambia fondos, letras, líneas y esquinas. No cambia ningún número ni texto. El rojo, el ámbar y el verde
  pueden variar de tono, nunca de significado.
* Las letras se sirven desde el sitio y solo se bajan al elegir un estilo que las usa. Licencia: `public/assets/fuentes/estilos/OFL.txt`.

## Decisiones

| Nº | Se decidió | En vez de | Costo |
|---|---|---|---|
| T610 | El estilo vale también en la sala | Que solo valga en la portátil, como el orden y lo plegado | Hay que comprobar cada estilo nuevo también a 1920×1080 en la sala |
| T611 | En papel sale siempre el estilo de siempre, en claro | Imprimir con el elegido | La hoja no se ve como la pantalla. A cambio, entra en A4 y no gasta tinta |
| T612 | La cabecera no dice «Vista personal» por un estilo | Avisarlo como lo quitado o reordenado | Ninguno: el estilo no cambia qué se ve ni qué dice, y el aviso hacía pasar la cabecera a otro renglón |
| T613 | Si nadie elige aquí, vale el modo claro u oscuro elegido en el resto del sitio | Un modo propio desde el principio | Son dos lugares donde se elige; manda el último que se tocó en el Tablero |
| T614 | Toda letra sale de `--font`, `--tb-titulo` y `--tb-cifra`, y la hoja no usa `!important` en letras ni tamaños | Fijar la letra en cada pieza | Un estilo nuevo tiene que respetarlo; lo exige una prueba, para que una letra legible o más grande siempre le gane |
| T615 | Una raya fina al pie dice que la lista sigue | La sombra de 11 px, que bajaba el contraste del último renglón hasta 3 a 1 según las letras del equipo | Se nota menos que la sombra. El renglón «Fuera de la vista» sigue nombrando los temas que faltan |

## Cómo se comprueba

`python/tests/test_tablero_estilos.py`: contraste de cada estilo en claro y oscuro en ocho vistas, tonos y contornos del mapa, que la pantalla entre entera
con los datos del 29 de diciembre en 1366×768, 1920×1080, teléfono y sala, que elegir no cambie ningún dato, y que nada se baje sin elegir.

## Qué puede fallar

* En una ventana de 1366×600, «Hoy» ya se pasaba 11 píxeles con el estilo de siempre. Ningún estilo es peor, pero tampoco lo arregla.
* Se midió con Chromium. Safari y Firefox pueden dibujar las letras un poco más anchas.
* Un texto oficial más largo que los de prueba puede pasar a otro renglón antes en «Prensa», cuya letra es la más ancha.
