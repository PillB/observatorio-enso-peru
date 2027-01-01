# 2026-12-31 · Cuántos números y cuánto texto lleva cada tema

**Pedido.** Quien usa el Tablero quiere bajar o subir la cantidad de indicadores de un tema (dos, o uno solo) sin que se descuadre, y un control deslizante en «Personalizar»
para llevar más o menos texto: en el mínimo, solo el número principal, su título y su variación porcentual. Pidió probar y capturar todas las combinaciones.

**Qué cambia.** Un tema puede llevar de uno a seis números; antes, hasta cuatro. El puesto vacío dice «Agregar un número…» y no «Ninguno». «Cuánto texto» tiene cuatro niveles:

| Nivel | Qué lleva cada número |
|---|---|
| Esencial | La cifra, su título y cuánto varió |
| Breve | Además, de cuándo es y los fallecidos |
| Completo | Lo de siempre: es el nivel de quien no toca nada, y no cambia ni un carácter |
| Con detalle | Además, debajo de cada cifra, su nombre completo, qué cuenta y su fuente |

En todos se dice lo que cambia el sentido de la cifra: «al menos», «parcial», «desde el», «prom.», «puede subir», lo que falta y por qué («sin dato de Piura», «sin UCI libre: Loreto»), lo atrasado y su fecha, «Proy.» y lo que está en rojo.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyó de dónde sale cada texto y qué limita la cantidad: T366 puso cuatro porque la pantalla no cabía; desde T710 una vista propia se corre por dentro | Sin prueba: es lectura |
| R1 | Meta: de uno a seis números, y cuatro niveles de texto que se ven al mover el control. Roles: UXA, DOM, DSV y QRE | `test_el_control_cambia_las_tarjetas_al_momento_y_deshacer_lo_devuelve` y `test_se_agrega_hasta_seis_y_se_baja_hasta_uno` |
| R2 | [Slider de la guía ARIA](https://www.w3.org/WAI/ARIA/apg/patterns/slider/): flechas, Inicio y Fin, y el nivel en palabras. Un `input` de tipo `range` ya los trae | La primera de R1 lo mueve con el teclado |
| R3 | Otras rutas, en la revisión de abajo | Sin prueba: es la comparación que decide |
| R4 | Formas de fallar, en la revisión de abajo | `tablero-texto.test.mjs` |
| R5 | Una función en `texto-nivel.js` que recibe los números y devuelve los mismos con menos o más texto; las tarjetas se dibujan como antes | `tablero-texto.test.mjs`, «con el texto de siempre los números son los mismos objetos» |
| R6 | Vuelta completa, una vez: cuatro niveles, de cero a seis números elegidos, seis diseños, cuatro periodos, dos días y seis pantallas; y cada indicador solo en su tema. Lo que salió, abajo | `test_cada_nivel_con_pocos_y_muchos_numeros_entra_y_no_pisa_nada` guarda un recorrido corto |
| R7 | Un nivel guardado que no existe es «Completo». Ni la sala ni el papel siguen el nivel | `test_ni_la_sala_ni_el_papel_siguen_el_texto_elegido` |
| R8 | Lo que no se resuelve aquí, en Queda | Sin prueba: es lo que falta |

**Lo que encontró la vuelta completa, ya corregido.**

- En «Números arriba» y «Tabla por departamento», el detalle alargaba la página hasta 517 px y seis números, hasta 62. Con números elegidos o con todo el detalle, los temas se corren por dentro.
- En el estilo «Fichas» esos dos diseños repartían el ancho según el texto: «Enfermedades» quedaba en 200 px y «Movimiento en masa» en 318, y «207.064» caía sobre su «i». Ya pasaba antes; ahora los temas se reparten igual.
- La flecha de subió o bajó caía sobre el detalle.
- Con cuatro o más números elegidos y menos de 1800 px de ancho, esos dos diseños los ponían de a dos en menos de 6 rem: «parcial» caía bajo la flecha y «hospitalizados» se partía. Ahora van de a uno.
- En un teléfono de 320 px con las marcas de color, «corte ayer 08:00» se salía 7 px de su columna.
- «1 nov–26 dic; parcial», «mañana del 29 dic» y «hospitalizados por leptospirosis» se salían hasta 21 px de una columna angosta.
- En lo esencial, la fecha y los departamentos en rojo salían dos veces.

## Decision red team

La decisión: un solo control de cuatro niveles para todos los temas, y seis números como máximo.

Otras rutas:

- Una casilla por cada pieza (fecha, fuente, fallecidos…): son más de seis casillas para lo que se pidió con un control, y deja combinaciones que nadie probó.
- Un control por tema: cinco controles; quien quiera menos en uno solo ya puede quitarle números.
- Esconder el texto con CSS: el lector de pantalla lo seguiría oyendo o perdería lo que falta, y «+11 %» no se puede armar con CSS.

Cómo podría estar mal:

1. Con poco texto se pierde una alerta. Fixed: lo rojo se dice en los cuatro niveles; «lo que cambia qué quiere decir la cifra se dice siempre».
2. «4» en lugar de «al menos 4». Fixed: la misma prueba, con cada salvedad.
3. El control se queda donde lo dejó la mano al deshacer. Fixed: `test_el_control_cambia_las_tarjetas_al_momento_y_deshacer_lo_devuelve`.
4. Un número sin con qué comparar muestra una variación inventada. Fixed: queda sin variación; «sin con qué comparar no se inventa».
5. Una salvedad nueva, con palabras que hoy no existen, se quita en «Esencial». Fixed el mismo día: T1845 reemplaza a T1033 ([ronda](2026-12-31-poco-texto-sin-callar.md)).
6. Con seis números y mucho texto, un tema queda en parte fuera de la vista. Trade-off T1032.
7. Alguien captura la pantalla en «Esencial» y la reenvía. Does not apply: la cabecera dice «Vista personal: texto «Esencial»».

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T1032 | Hasta seis números por tema, en lugar de cuatro (T366) | Con cinco o más, o con todo el detalle, hay que correr la lista; el renglón «Fuera de la vista» dice qué falta | Se pidió poder aumentar, y una vista propia ya no alarga la página (T710) |
| T1033 | Las salvedades se reconocen por sus palabras | Una frase nueva con otras palabras hay que sumarla a `SALVEDAD` | Cambiar cómo cada fuente arma su texto tocaba veinte lugares |
| T1034 | «Cuánto texto» vale para las tarjetas de los temas, y no para el mapa, el frente interno, la sala ni el papel | Quien quiera menos texto también ahí no lo tiene | La sala y el papel son de todos; lo interno ya va en dos renglones |

**Queda.** Nadie lo probó con un lector de pantalla de verdad ni con personas. No se midió en Firefox ni en Safari en este equipo.
