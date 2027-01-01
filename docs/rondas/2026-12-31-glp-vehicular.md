# 2026-12-31 · La señal de GLP vehicular sale en el Tablero, a prueba

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que ya falló aquí y vuelve a tocar: un dato viejo dicho como de hoy, una lista cortada que no lo decía, un archivo cambiado que se leyó igual y un «sin dato» tomado por cero | `test_glp_senal.py`: cada una se simula |
| R1 | El propietario pidió mostrarla ya, con todo conectado, y quitarla solo si aparece una falla que la rompa. La regla y la prueba de enero no se tocan. Papeles: DOM, DSV, UXA, PRL, QRE | `test_cuenta_lo_mismo_que_la_regla_hecha_a_mano` |
| R2 | OSINERGMIN genera la lista cerca del mediodía, con todo el año y 3,4 MB más por día. No se le pidió nada desde aquí. La cuenta de septiembre a diciembre la hizo el propietario en su computadora | `test_la_regla_repite_lo_que_dio_la_prueba_de_septiembre_a_diciembre` |
| R3 | Tres rutas para leerla cada día: GitHub, una Mac y el flujo de n8n del PR 501. El Excel de ese flujo no dice qué días registró cada grifo, así que no sirve para esta regla; la Mac queda de segunda. La comparación, en [glp-senal](../tablero/glp-senal.md#las-rutas-que-se-compararon) | `test_glp_red.py`: las tres respuestas posibles del servidor |
| R4 | Las objeciones, abajo | Las pruebas que se nombran |
| R5 | Regla, cuenta, pedido y documento en cuatro módulos; un flujo nocturno; un paso en la publicación; un bloque en el detalle de combustible; una pieza común para la «t»; un interruptor | `test_glp_flujo.py`, `test_glp_pantalla.py`, `senal-glp.test.mjs` |
| R6 | Las pruebas propias pasan, y la suite de Python sin navegador encontró dos faltas: el cliente no se cuidaba de la red local y OSINERGMIN no estaba en la lista de fuentes. Se rompió el programa de 60 maneras, una por vez: 49 las vio alguna prueba y 11 no; con casos nuevos se ven las 60. La cuenta coincide en 115 de 115 días con el programa que usó el propietario. Las pruebas del navegador corren solo en GitHub, y la primera vuelta encontró dos faltas de verdad: `tb-junto` ya era la clase de la leyenda, y darle otro estilo le sumó 2 px de alto a la sala; y el título del bloque saltaba un nivel cuando faltaba el resto del tema. La clase ahora es propia, con su prueba. También faltaba `config/senal-glp.json` en los papeles de revisión | `test_glp_regla.py` |
| R7 | Se simuló: columna renombrada, movida o de más; otra forma de escribir la fecha; provincias con otro nombre; archivo cortado, vacío, más viejo o con días de menos; servidor que se niega, redirige, no contesta o ignora el pedido parcial; año nuevo con el mismo nombre y con otro; todo el país callado | `test_glp_senal.py`, `test_glp_red.py` |
| R5, otra vez | Al unir `main` llegó el cuadro de precios de combustible (#501). La señal va justo antes, por el mismo sitio del programa: los precios no dicen si hay GLP, y son una tabla larga que la dejaba al final | `senal-glp.test.mjs`: antes de los precios. En el navegador, `test_glp_pantalla.py` comprueba el orden de los tres; su primera versión fallaba con el orden bueno, porque leía solo la primera clase de la tabla de emergencias |
| R5, tercera vez | Al unir `main` llegaron dos reglas del propietario. Los límites y lo pendiente salen de la pantalla (#590), y cada texto dice desde qué nivel de «Cuánto texto» se ve (#609). Se fueron «no quiere decir que haya GLP», «sin confirmar», «por ahora no se sabe», lo que no ve y la revisión de febrero. Ahora están en [limites-y-pendientes](../tablero/limites-y-pendientes.md#glp-vehicular). Quedan a la vista, con cualquier nivel: «posible», «no oficial», qué se cuenta, la fecha y «sin datos» con su motivo | `test_tablero_sin_pendientes.py`, `test_tablero_texto_en_todo.py`, `senal-glp.test.mjs`: lo que se ve con «Esencial» |
| R8 | Falta ver la primera corrida de verdad: solo ella dirá si OSINERGMIN le entrega el archivo a GitHub. El mapa del Tablero no se volvió a copiar. Volver atrás: apagar `config/senal-glp.json` | Sin prueba: es el informe |

## Decision red team

1. «Ninguna señal» se lee como «hay gas». Fixed: la pantalla dice qué se comparó, «Ninguna provincia revisada se aparta del resto del país»; con cualquier nivel de texto, el renglón siguiente dice que se cuentan precios registrados y no cuánto GLP queda, y ninguna pantalla dice «abastecido» ni «normal» (`senal-glp.test.mjs`).
2. Un desabastecimiento en todo el país no se ve y la señal sale tranquila. Fixed: si callan grifos en todo el país, se esconde y dice por qué (`test_glp_senal.py`). Gap: uno nacional que callara a menos de la cuarta parte de los grifos no la esconde, y la pantalla ya no lo dice. Trade-off T934.
3. Un día de feriado da una alarma falsa. Fixed: compara con el resto del país, que también tuvo feriado. Gap: un feriado de una sola provincia no se distingue; por eso dice «posible».
4. Se publica un dato personal. Fixed: el documento no admite ningún campo de más y se busca cada dato inventado en todo lo que sale (`test_glp_privacidad.py`).
5. Se carga de más el servidor de OSINERGMIN. Fixed: un pedido al día, de noche, sin repetir en 20 horas ni insistir ante un «no» (`test_glp_red.py`, `test_glp_flujo.py`).
6. La «t» se lee como toneladas. Fixed: va en el nombre y no en una cifra, como superíndice; un lector de pantalla oye «en prueba» (`test_glp_pantalla.py`).
7. Se cree que es un nivel de alerta. Fixed: no lleva color, no entra a ningún tema y no sale fuera del detalle (`test_glp_pantalla.py`).
8. Enero empieza sin historia y sale «ninguna señal». Fixed: dice que aún faltan datos y desde cuándo sale la señal (`test_glp_senal.py`).
9. Se pensó en esconderla también cuando salen «demasiadas» provincias a la vez. Does not apply: escondería una crisis grande de verdad, que es cuando más sirve.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T990 | 2026-12-31 | Se muestra a prueba antes de confirmarla con datos nuevos | Puede dar una alarma falsa a la vista de todos. Acertó cuatro señales de una sola crisis | Lo decidió el propietario. Dice «posible» y «no oficial», y no avisa a nadie | En febrero de 2027, con los registros de enero |
| T991 | 2026-12-31 | Los datos valen cuatro días | Hasta cuatro días después puede decir «posible» de algo ya resuelto | Llegan uno o dos días tarde y no se sabe si la lista se genera los fines de semana. La fecha se ve siempre | Tras tres semanas de corridas |
| T992 | 2026-12-31 | En enero no se junta la lista de 2027 con la de 2026 en la nube | Casi todo enero, hasta el 28, puede decir que aún faltan datos | Juntarlas pide guardar el código de cada grifo, y aquí solo se guardan cuentas. En una computadora sí se puede | El 29 de enero de 2027 |
| T993 | 2026-12-31 | Si el servidor lo permite, se piden solo los últimos 200 MB | Si las filas no vinieran por día se pide además la lista entera | Es la sexta parte del archivo; el programa revisa el orden antes de fiarse | Con el registro de la primera corrida |
| T994 | 2026-12-31 | Una falla de la red deja la señal anterior en vez de esconderla | Un día sin lectura no salta a la vista | Lo anterior sigue siendo cierto, con su fecha; se dice que la última lectura falló, y a los cuatro días se esconde | Si pasa más de dos veces en un mes |
| T995 | 2026-12-31 | Tras un «no» de OSINERGMIN se espera siete días | Si fue un tropiezo de un día, se pierde una semana | Insistir ante una negativa es peor | Si ocurre |
| T996 | 2026-12-31 | No se comparte la bajada con los precios de combustible (#501) | El mismo servidor recibe tres lecturas al día: dos de su Excel y una de esta lista | El Excel de ese flujo no trae los días que registró cada grifo | Si OSINERGMIN publica un archivo por día |
| T997 | 2026-12-31 | El mapa del Tablero no se vuelve a copiar en este PR | El mapa no muestra el bloque nuevo hasta la próxima copia | Copiarlo pide un navegador que aquí no había; no cambia ningún lugar, se suma al detalle de combustible | En el próximo PR que lo copie |
| T934 | 2027-01-01 | La pantalla no dice que la señal no ve un desabastecimiento de todo el país | Si faltara GLP en casi todo el país y callaran menos de la cuarta parte de los grifos, se leería «Ninguna provincia revisada se aparta del resto del país», que es cierto, sin advertir que falta en todos lados | Es la regla del propietario para todo el Tablero: los límites van en `limites-y-pendientes.md`. El renglón que dice qué se cuenta se queda | En febrero de 2027, con los registros de enero |

Not reviewed by DOM, DSV, UXA, PRL, QRE.
