# 2026-12-31 · La proyección del dengue en la ventana de su número, con un botón para verla o no

**Pedido.** Que la proyección se abra desde el detalle del número y que se pueda prender y apagar, con su rango y dicho que es una estimación del sitio y no oficial. El
cálculo está en [la ronda de la proyección](2026-12-31-dengue-proyeccion.md).

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | La ventana de cada número ya existe, igual que la vista que cada navegador recuerda. Se usan las dos: nada nuevo en la primera pantalla | `test_la_ventana_del_dengue_trae_la_proyeccion_y_apagarla_se_recuerda` |
| R1 | Meta: quien la lee sale con el rango y sus fechas, y sabe de quién es. Una cifra sola se toma por segura | «primero el rango y sus días, después el valor central, y de quién es» |
| R2 | Seis motivos por los que puede faltar, cada uno con su frase. Ninguno deja un hueco ni un número a medias | «cuando no la hay dice por qué, y nunca muestra una cifra» |
| R3 | Encontrado: sin límite de edad, una copia vieja del documento seguiría mostrando semanas pasadas como futuras. Usa el mismo límite que la página de dengue | «con las semanas ya pasadas, o sin un corte nuevo en más de diez días, no se muestra» |
| R4 | Equipo rojo: si la proyección viene fallando, su aviso se lee junto al rango y no después de la explicación | «si la proyección viene fallando, su aviso va antes de cualquier explicación; los de otra cosa no van aquí» |
| R5 | El botón es un interruptor para el lector de pantalla, conserva el foco al tocarlo y su nombre es el que se lee | «apagada queda su botón, que dice que está apagada, y nada de la cifra» |
| R6 | Dos pestañas: deshacer en una no prende lo que se apagó en otra | «deshacer lo que cambió otra pestaña no la vuelve a prender» |
| R7 | Llegar tarde: se redibuja solo ese bloque y no le quita el foco a quien está en otra parte | «al llegar el documento se completa sola, y no le quita el foco a nadie» |
| R7 | Una vista guardada antes de esto se lee igual, y apagarla no la vuelve «Vista personal» | «una vista guardada antes la muestra; apagarla no la vuelve una vista personal ni la prende «Volver a la vista original»» |
| R7 | Encontrado en GitHub: la proyección leía una función de la subpestaña del dengue. Si esa subpestaña venía rota, no abría la página entera. La función pasó a `dengue-vigencia.js` | «la página abre sin cargar ninguna subpestaña: si una está rota, el resto se sigue viendo» |
| R8 | A propósito se dañó cada parte en una copia aparte, con una sana de control | 15 daños: los 15 se detectan en `tablero-proyeccion-dengue.test.mjs` |

## Decision red team

La decisión: un bloque dentro de la ventana de los casos de dengue, prendido de siempre, con un botón que se recuerda.

Otras rutas:

- En la tarjeta, al lado del número: se lee como un dato más, no cabe el rango en una portátil y la pantalla ya no tiene lugar.
- Un gráfico con la banda: ayuda a ver el ancho, pero repite lo que dicen dos cifras y es otra pieza que cuidar. Si se pide, sale de los mismos datos.
- Apagado de siempre: quien no sepa que existe no la encuentra, y ya hizo falta abrir la ventana para llegar.

Cómo podría estar mal:

1. Quien abre la ventana toma el valor central como pronóstico. Fixed: el rango va primero y en negrita; el valor central, después.
2. Prendida de siempre, la ve quien no la pidió. Trade-off T928.
3. El lugar no está acordado con quien arma la vista. Trade-off T929.
4. El documento llega después de abrir la ventana. Fixed: dice «Cargando…» y se completa sola al llegar, sin mover el foco.
5. El rango se lee como de un departamento. Fixed: con un departamento elegido no se muestra, igual que las otras tablas del país.
6. La cifra oficial y la proyección no suman lo mismo, porque una cuenta lo notificado. Fixed: dice cuántos se estiman en las últimas cuatro semanas, contando los que faltan notificar.
7. Una cuenta sin «Lo que viene» la ve igual. Does not apply: es pública, y «Indicadores» ya le muestra las líneas de pronósticos propios.
8. Un pronóstico en un sitio con marca de gobierno se toma por oficial. Fixed: lo dice al lado del rango, no al pie de la página.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T928 | Prendida de siempre dentro de la ventana | La ve quien no la pidió | Abrir la ventana ya es pedir más, y apagada no se encontraría. Un toque la quita y no vuelve |
| T929 | Armar la vista antes de acordar su lugar | Podría tener que moverse | Es una pieza aparte con una sola llamada; mientras tanto queda en borrador |

**Queda.** Acordar el lugar con quien arma la vista. Mientras tanto, el cambio queda en borrador.
