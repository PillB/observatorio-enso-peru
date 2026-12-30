# 2026-12-30 · Los ríos del mapa no tapan un aviso

**Pedido.** Tres fallas que quedaron de la PR 459, ya publicada. Codex halló dos: con «Ríos y quebradas» encendido, un río podía tapar un distrito chico en rojo, y un archivo de
ríos con otra forma detenía el mapa. La revisión automática halló la tercera: sin un mapa a la vista, el pie igual describía los ríos. Los ríos empiezan apagados.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | La prueba que había mide cuánto tapan los ríos de un departamento entero, no de cada distrito | `test_los_cauces_dejan_ver_el_color_del_departamento` |
| R1 | Meta: a 400 px de ancho, todo distrito en naranja o en rojo deja ver al menos la mitad de su color | `test_un_rio_no_esconde_un_distrito_en_rojo` (falla sin el arreglo) |
| R2 | Medido con los trazos del sitio: a 400 px, 290 de los 1891 distritos perdían más de la mitad de su color, y Corrales pasaba de 11,6 a 4,7 píxeles; a 180 px, a cero | La misma prueba |
| R3 | Otras rutas, abajo | Sin prueba: es la comparación que decide |
| R4 | Equipo rojo, abajo | Las pruebas que nombra |
| R5 | El contorno de lo que está en naranja o en rojo se vuelve a dibujar encima de los ríos, de 1,5 px y con su color; el rojo va al final | `con los ríos encendidos, el contorno de lo que está en naranja o en rojo va encima, y el rojo al final` en `tablero-cauces.test.mjs` |
| R6 | Con el arreglo, ningún distrito pierde más de la mitad a 400 px. A 180 px son 1 y no 736; Corrales se ve entero | `test_un_rio_no_esconde_un_distrito_en_rojo` |
| R7 | Un archivo que no trae sus listas de trazos cuenta como falla: el pie lo dice, el mapa sigue y se vuelve a pedir | `test_si_los_rios_no_cargan_lo_dice_y_el_mapa_sigue`, y las siete formas raras de `tablero-cauces.test.mjs` |
| R7b | Sin un mapa a la vista (capa sin dato, o el del país no llegó) el pie calla y el botón sigue encendido | `el pie habla de los ríos solo si hay un mapa debajo, y el botón sigue encendido` |
| R8 | Queda sin mirar en un teléfono de verdad | Sin prueba: pide una cuenta |

## Decision red team

**Alternativas.** (a) Volver a pintar enteros los distritos chicos: cortaba los ríos en 1448 de los 1891 distritos. (b) Ríos más delgados o sin borde claro: el azul se pierde sobre el rojo, y ya se
había medido en la PR 459. (c) Apagar los ríos donde hay un aviso: es donde más interesa verlos.

1. **El contorno tapa los ríos.** `Trade-off T824`: si todo el país estuviera en rojo, a 400 px se seguiría viendo el 60 % de su trazo.
2. **Un dato a medias sale con contorno de aviso.** `Fixed:` lo que va con trama no lo lleva (`sin ríos no hay nada encima, y lo que no se sabe no lleva un contorno de aviso`).
3. **El contorno se come el toque del departamento.** `Fixed:` no recibe el puntero, igual que los ríos (`test_el_boton_dibuja_los_rios_y_al_acercar_salen_las_quebradas_y_no_pinta_un_aviso`).
4. **La revisión rechaza un archivo bueno.** `Fixed:` los 26 del sitio la pasan (`los 26 archivos del sitio pasan esa revisión`).
5. **Los tramos del dengue y de «Dónde coinciden» no llevan contorno.** `Trade-off T825`.

## Compensaciones

- **T824.** Con los ríos encendidos, cada distrito en naranja o en rojo interrumpe el río en su borde, y dos distritos en rojo seguidos pierden la línea clara que los separaba.
- **T825.** Solo lo llevan los niveles de aviso. En las capas por tramos, un río todavía puede tapar el color de un distrito chico; la lista de al lado lo dice.
