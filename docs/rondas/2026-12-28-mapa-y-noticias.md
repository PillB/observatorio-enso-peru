# 2026-12-28 · El mapa de alertas y las noticias: un color, una cuenta y una página para cada aviso

En la vuelta del 25 de diciembre, varias personas de prueba llegaron a «Noticias» con prisa y se fueron con otra idea de lo que
pasaba: colores que no eran los de la leyenda, dos cuentas distintas del mismo filtro y avisos que abrían una pantalla de código.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El mapa, la leyenda, la lista y la cronología salían de cuentas parecidas y no de la misma. Es la causa de los niveles de otro lugar (18 y 25 de diciembre), ahora en la misma pantalla | `test_mapa_y_noticias.py` |
| R1 | Meta: en «Noticias», el mismo aviso con el mismo color, nivel y cuenta en cada parte; lo rojo primero; y ningún enlace que abra un archivo de datos sin decirlo. Puertas G1b, G4 y G6. Roles: DOM, DSV, ADV, UXA y QRE | Las de abajo |
| R2 | Medido en la edición del 25 de diciembre: con las capas prendidas el rojo se veía granate y el amarillo, oliva; Cajamarca decía «6 vigentes y 1 próximo» sobre una lista de 4; «Perú» pintaba 2 466 noticias de una vez, 747 799 px en un teléfono; los avisos rojos más viejos quedaban en «y 42 avisos más»; el cuadro medía hasta 970 px en una ventana de 768 | Las mismas |
| R3 | Rutas: corregir cada pantalla (ya falló dos veces); una página nueva (se pierde lo que la gente conoce); o una cuenta y una pieza por problema. **Elegida** la tercera: `cuadro.js` (el cuadro que no tapa), `foco.js` (a dónde va el foco cuando algo se redibuja), `lista-larga.js` (20 filas y cuántas faltan) y `enlaces.py` con `enlaces.js` (la página para personas y el archivo que se leyó) | `lista-y-cuadro.test.mjs`, `enlaces.test.mjs`, `test_enlaces.py` |
| R4 | Abajo | Abajo |
| R5 | `alertmap.js`, `app.js` (Noticias), `boletin.js` y `boletin.py` (los enlaces), `news.py`, `sourcefeed.py` y `archive.py` (`dataUrl` y `urlOf`), y la portada, que lleva al mapa (`?ver=mapa`) | `test_mapa_y_noticias.py`, `test_enlaces.py` |
| R6 | 60 mutaciones al azar (semilla 2813) de las 388 posibles en el JS de la rama: las pruebas que había atraparon 36. Para 19 de las otras 24 se escribió una prueba, y cada una falla con su mutación. Quedan 5 sin efecto visible: una redibuja lo mismo, dos cambian el borde exacto de un píxel, una cambia la fase en que se oye una tecla y una cambia cuándo se cuenta el uso del cuadro | Las mismas, `lista-y-cuadro.test.mjs` |
| R7 | Teléfono de 320 px con la letra al doble, solo teclado, dedo que baja sobre el mapa, doble toque en «Ver más», la página abierta a medianoche, y una edición anterior a `dataUrl` | `test_con_el_texto_al_doble_nada_se_sale_de_un_telefono_chico`, `test_ningun_control_del_mapa_pierde_el_foco`, `test_bajar_con_el_dedo_sobre_el_mapa_no_abre_el_cuadro`, `test_un_doble_toque_en_ver_mas_no_abre_una_noticia`, `test_la_pagina_abierta_pasa_la_medianoche`, `test_una_publicacion_anterior_sigue_sirviendo` |
| R8 | Informe en el PR. Para volver atrás: revertir el PR; `dataUrl` y `urlOf` son campos que se agregan, y las páginas de antes los ignoran | Sin prueba: es un informe |

## Decision red team

1. Con 20 filas, quien busca con Ctrl+F no halla la noticia. Trade-off T264: la página tiene su propio buscador, que mira todas.
2. Sin relleno, las zonas de un aviso casi no se ven. Fixed: borde de rayitas y puntitos, con el mismo contraste en los dos temas, `test_los_colores_del_mapa_son_los_de_la_leyenda`.
3. Ordenar por nivel esconde lo más nuevo. Fixed: dentro de cada nivel va primero lo más nuevo, y cada tarjeta dice su fecha, `test_la_lista_pone_lo_rojo_primero_y_dice_lo_que_falta`.
4. La página de la institución no dice nada de ese aviso. Trade-off T265: se ofrece con su nombre, y al lado el archivo que se leyó.
5. Una regla de enlaces escrita dos veces (Python y JavaScript) se separa con el tiempo. Gap: la de JavaScript solo sirve a las ediciones anteriores al 28 de diciembre; cuando no quede ninguna en línea, se borra.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T264 | 2026-12-28 | Noticias crea 20 filas, dice cuántas faltan y de qué nivel, y deja pedir más | Ctrl+F e imprimir solo ven lo que ya se pidió | Con todas, un teléfono cargaba 59 826 elementos y la página medía 747 799 px | Si alguien pide imprimir la lista entera |
| T265 | 2026-12-28 | Un aviso sin página propia no enlaza su título; ofrece la página de su institución y, aparte, el «archivo de datos» | Un toque menos directo a la fuente | El título abría una respuesta de datos que nadie entiende | Si el SENAMHI publica una página por aviso |

## Revisión independiente (commit a29592e76)

**UXA+SEC: ADVICE ONLY.** Un enlace mal formado en el RSS de un medio detenía el armado de las noticias (alto,
corregido); `peligro=constructor` dejaba la lista en blanco y el cuadro del mapa decía «1 próximos» (bajos, corregidos).

**DOM+DSV y QRE: APPROVE WITH CHANGES.** El CSV de avisos había perdido la dirección que se leyó (medio, corregido:
columna `datos`). El correo enlazaba un departamento a un aviso de nivel menor con página propia (bajo, corregido).
«Quedan …» cuenta como «en naranja» un aviso que recién empieza mañana (bajo, **no se cambia**: ya era así en `main`
y el código dice que es a propósito). Objeción más fuerte: en las capas de SENAMHI el título ya no lleva a un aviso
concreto, sino a la página de la institución; la dirección leída queda en el CSV y en el JSON.

Cada prueba nueva falla sin su arreglo.
