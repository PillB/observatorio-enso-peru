# Cinco estilos a elegir, en claro y en oscuro

Pedido del propietario del 29 y 30 de diciembre de 2026: alternativas de estilo, cada una en claro y en oscuro, con el contraste medido, y que se
queden en «Personalizar» para que cada persona elija. El de siempre sigue siendo el que se ve al abrir.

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

## Cómo se comprueba

`python/tests/test_tablero_estilos.py`: contraste de cada estilo en claro y oscuro en ocho vistas, tonos y contornos del mapa, que la pantalla entre entera
con los datos del 29 de diciembre en 1366×768, 1920×1080, teléfono y sala, que elegir no cambie ningún dato, y que nada se baje sin elegir. Al medir se
hallaron y corrigieron un botón ilegible en «Señal», contornos del mapa débiles en tres estilos y hasta 53 píxeles de alto de más.

## Qué puede fallar

* En una ventana de 1366×600, «Hoy» ya se pasaba 11 píxeles con el estilo de siempre. Ningún estilo es peor, pero tampoco lo arregla.
* Se midió con Chromium. Safari y Firefox pueden dibujar las letras un poco más anchas.
* Un texto oficial más largo que los de prueba puede pasar a otro renglón antes en «Prensa», cuya letra es la más ancha.
