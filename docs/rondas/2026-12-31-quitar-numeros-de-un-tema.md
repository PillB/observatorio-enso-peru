# 2026-12-31 · Quitar un número de un tema se ve y se hace con un toque

**Pedido.** Quien usa el Tablero avisó de un error: en «Personalizar» podía cambiar qué número muestra un tema, pero no quitarlo. Quería, por ejemplo, dejar solo dos
en «Enfermedades».

**Qué pasaba.** Quitar ya funcionaba, pero solo eligiendo «Ninguno» dentro de cada lista desplegable. Nada en la ventana lo decía, y la nota de arriba hablaba solo de elegir otro.
Los temas y los bloques sí tienen su casilla a la vista: los números eran lo único sin un control propio para quitarlos.

**Qué cambia.** Cada número puesto lleva al lado un botón «Quitar». La nota dice que se pueden ver menos y que queda al menos uno. «Ninguno» sigue en la lista.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se repitió en el navegador con el día archivado: con «Ninguno» se quita en los cinco temas y en los seis diseños, así que lo que faltaba era un control a la vista. Ninguna PR abierta lo tocaba; #531 y #562 cambian los mismos archivos en otras líneas | Sin prueba: es la reproducción, y la de R1 la fija |
| R1 | Meta: dejar «Enfermedades» en dos números con dos toques, y que siga así al volver. Roles: UXA, DOM, DSV y QRE | `test_con_quitar_enfermedades_queda_con_dos_claves`, que falla en `main` |
| R2 | [WCAG 2.2, 2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum) (tamaño del toque) y [2.4.3](https://www.w3.org/WAI/WCAG22/Understanding/focus-order) (el foco sigue un orden con sentido); en [NN/g](https://www.nngroup.com/articles/recognition-and-recall/), reconocer a la vista cuesta menos que recordar | La de R1 mide el sitio y el foco |
| R3 | Otras rutas, en la revisión de abajo | Sin prueba: es la comparación que decide |
| R4 | Cinco formas de fallar, en la revisión de abajo | `test_quitar_uno_que_otra_pestana_ya_quito_no_se_lleva_a_su_vecino` |
| R5 | Un botón en `elegir.js` y una acción en `personalizar.js`, con la función que ya quitaba (`enSuLugar`). No cambia lo que se guarda | `tablero-formulas.test.mjs`, «cada número puesto tiene su botón «Quitar»…» |
| R6 | Daños a propósito, con una copia sana de control: quitar por el lugar, permitir quitar el último, no devolver el foco y no marcar el último. Cada uno hace fallar una prueba | Las de R1, R4 y R5, y `test_el_ultimo_numero_no_se_quita_y_dice_por_que_y_deshacer_los_devuelve` |
| R7 | Un número que ya no existe se salta como antes, y su botón no sale. Lo guardado tiene la misma forma: una pestaña con el código anterior lo entiende | «si nada de lo guardado existe ya…», en `tablero-formulas.test.mjs` |
| R8 | Lo que no se resuelve aquí, en Queda | Sin prueba: es lo que falta |

## Decision red team

La decisión: un botón «Quitar» junto a cada número puesto, y que siempre quede uno.

Otras rutas:

- Cambiar «Ninguno» por «Quitar este número» dentro de la lista: sigue escondido hasta abrirla.
- Una casilla por cada número posible: «Servicios» y «Enfermedades» ofrecen muchos, la ventana crece y se pierde el orden, que hoy es el de los lugares.
- Una «×» en la tarjeta: al lado de la «i» y del número que abre su lista, en un teléfono se quitaría uno sin querer.

Cómo podría estar mal:

1. Quitar un número esconde una alerta. Does not apply: el color del tema sale de todos sus datos, y lo rojo se nombra debajo; «elegir otros números no esconde un rojo…».
2. Con teclado, el botón desaparece y el foco se pierde. Fixed: pasa al que quedó en su sitio, `test_con_quitar_enfermedades_queda_con_dos_claves`.
3. Otra pestaña ya lo quitó y se va el vecino. Fixed: se busca por su nombre, `test_quitar_uno_que_otra_pestana_ya_quito_no_se_lleva_a_su_vecino`.
4. Se quita por error. Fixed: «Deshacer estos cambios» lo devuelve, `test_el_ultimo_numero_no_se_quita_y_dice_por_que_y_deshacer_los_devuelve`.
5. Alguien quiere quitar todos. Trade-off T1030.
6. En 320 px el botón le quita ancho a la lista. Trade-off T1031.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T1030 | El último número de un tema no se quita; el botón lo dice al tocarlo | Quien no quiere ver ningún número tiene que quitar el tema entero, en «Los cinco temas», si hoy no está en alerta | Un tema con su color y sin ningún número no dice de qué es el color |
| T1031 | El botón lleva la palabra y no un signo | La lista queda más angosta, y un nombre largo se corta antes hasta abrirla | «Quitar» se entiende sin adivinar, y un signo solo no |

**Queda.** El botón de las subpestañas con números propios y la forma de agregar más llegaron el mismo día ([ronda](2026-12-31-cuantos-numeros-y-cuanto-texto.md)). Nadie lo probó con un lector de pantalla de verdad ni con personas.
