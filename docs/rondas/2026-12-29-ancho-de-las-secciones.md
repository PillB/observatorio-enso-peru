# 2026-12-29 · El ancho de las secciones de «Cómo amaneció»

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El propietario pidió cambiar el ancho de «Frente externo», el mapa y «Frente interno» corriendo el borde, plegar cualquiera, y dar toda la pantalla a una o a dos | `test_arrastrar_el_borde_da_ancho…` |
| R1 | Que quien mira decida qué ver más grande sin que se corte un texto ni desaparezca un rojo. Papeles: UX, QRE | `test_con_ningun_ancho_se_corta…` |
| R2 | El W3C describe el [borde movible](https://www.w3.org/WAI/ARIA/apg/patterns/windowsplitter): flechas, Inicio, Fin, y Enter para plegar. [WCAG 2.2, 2.5.7](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements) pide otra forma sin arrastrar, y el teclado solo no alcanza | `test_con_el_teclado…`, `test_sin_arrastrar…` |
| R3 | 1: guardar píxeles (en otra pantalla no sirven). 2: solo vistas listas (el pedido era cualquier proporción). 3: una biblioteca (una dependencia para cien líneas). Elegida 4: partes de 100, con borde, botones y cinco vistas listas | `mover un borde solo cambia las dos secciones…` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `anchos.js` lleva las cuentas y el borde. Los anchos van en el contenedor, que no se redibuja: la página no admite estilos en el HTML | La misma de R0 |
| R6 | Diez repartos en tres pantallas. Al mirarlos aparecieron un tercio de pantalla vacío con «Frente externo» plegado y palabras partidas con él angosto | `test_con_ningun_ancho_se_corta…` |
| R7 | T461 a T464 y T472 | Ver abajo |
| R8 | Falta probarlo con el dedo en una tableta de verdad | Ninguna |

## Compensaciones

- **T461.** Con «Frente externo» en su mínimo, sus números van en una columna y la página se desplaza un poco hacia abajo en una portátil. Cortar un texto sería peor.
- **T462.** Con dos plegadas, cada tira dice solo su nombre y su peor color. Lo demás se ve al abrirla.
- **T463.** El Modo sala, el papel y las pantallas de menos de 1100 px no siguen los anchos: la sala es de todos, y en un teléfono las secciones van una debajo de otra.
- **T464.** Solo en «Cómo amaneció». «Lo que viene» se pliega como antes.
- **T472.** En «Tabla por departamento» los anchos no se cambian: con menos ancho, la tabla se corre de lado y se pierden columnas de vista. Los demás diseños parten de su propio reparto.

## Decision red team

1. Se pliega «Frente externo» y se pierde un rojo. Fixed: la tira dice el color de cada tema, y el titular y la franja no cambian (`test_plegada_frente_externo_sigue_diciendo…`).
2. Se pliegan las tres. Fixed: queda siempre una abierta (`en «Cómo amaneció» queda siempre una sección abierta…`).
3. Un temblor de la mano cambia el ancho, o se arrastra sin querer. Fixed: hacen falta 3 píxeles, Escape lo deja como estaba y doble clic vuelve al normal (`test_escape_deja…`).
4. Cada toque de flecha corre el borde un poco más de lo que dice. Fixed: se parte de lo elegido y no de lo medido (`test_con_el_teclado…`).
5. La pantalla se redibuja mientras se arrastra y el borde queda pegado al puntero. Fixed: sin botón apretado se suelta y se guarda (`test_si_la_pantalla_se_redibuja…`).
6. Lo guardado está roto. Fixed: vuelven los de siempre y el resto de la vista queda (`un ancho guardado que no se entiende…`).

## Revisión separada

La hizo alguien que no escribió el cambio, junto con la de [los pesos](2026-12-29-pesos-del-color-de-un-tema.md). Halló trece fallas; las trece se corrigieron.

| Falla | Ahora | Prueba |
|---|---|---|
| Plegada, «Frente externo» no decía que un rojo no se reflejaba en el color | Lo dice, también en la tira angosta | `test_plegado_frente_externo_no_calla…` |
| Plegada y sin datos, parecía en calma | «Falta dato: 5 temas» | `test_plegado_y_sin_datos…` |
| Plegada, no se veía el estado de El Niño ni lo que la persona quitó | Están en la tira | `test_plegado_frente_externo_no_calla…` |
| Un peso de 0 en una regla del equipo se llevaba también el nivel de la institución | Cada una es un componente, y el de la institución no lleva peso | `una regla del equipo sobre el nivel de una institución…` |
| En la sala, el botón decía rojo y su explicación, el promedio de una persona | Los dos dicen lo de siempre | `test_en_la_sala_el_boton…` |
| Con una plegada se podía guardar un ancho que después cortaba un texto | El mínimo se aplica al dibujar, sea lo que sea lo guardado | `ninguna sección se dibuja bajo su mínimo…` |
| Con los temas arriba, «más ancha» le daba el ancho a otra | Se reparte entre las que comparten renglón | `test_en_un_diseno_con_los_temas_arriba…` |
| La primera flecha movía tres y no dos, y no se podía volver al normal | Mueve dos; al volver no se guarda nada | `test_la_primera_flecha…` |
| Un dato nuevo a medio arrastrar movía el borde | Espera a que se suelte | `test_un_dato_que_llega…` |
| Una fórmula nueva heredaba el peso de una borrada | El peso se va con ella | `al borrar una fórmula…` |
| Con todos en 0 decía que nadie fijó un corte | Dice que la persona los quitó de la cuenta | `si la persona les puso 0 a todos…` |
| Solo contaba lo tapado del peor color | «1 en rojo y 3 más» | `lo tapado se cuenta entero…` |

La decimotercera, lo guardado con un ancho imposible, es la misma del mínimo.
