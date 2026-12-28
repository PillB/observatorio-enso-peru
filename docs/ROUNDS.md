# Registro de rondas

**Desde el 28-12-2026, cada entrada nueva es un archivo en [`docs/rondas/`](rondas/)**, con la fecha y el tema en el nombre
(`2026-12-28-menos-maquinas-por-pr.md`). Aquí quedan las anteriores. Dos ramas que escribían arriba de este archivo chocaban
siempre, y resolverlo repetía todas las pruebas.

Una entrada por tarea, la más nueva arriba, con los pasos R0 a R8 de [AGENT.md](../AGENT.md), sección 2. Sirve para que
la tarea siguiente empiece por lo que ya falló. Si un paso no aplica, se escribe por qué.

## 2026-12-28 · Modo sala: lo que quedó fuera, y un televisor que nadie toca

Seis hallazgos de una revisión del código en busca de listas que se cortan sin decirlo y de elecciones que se pierden.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «Otros 5 temas: ninguno en aviso» salía con cinco temas sin dato o con uno que estaba en rojo y calló: lo contrario de «lo que deja de llegar no mejora nada». `paraSala` cortaba zonas y medidas antes de dibujar, así que nadie podía decir de cuántas eran | «lo que quedó fuera de la sala no pasa por tranquilo…», «en la sala, «Lo que viene» dice de cuántas…» |
| R1 | Meta: en el televisor, todo recorte dice su total, y la pantalla vuelve a girar sin que nadie la toque | Las de abajo |
| R2 | El navegador da la pantalla completa solo tras un toque: al recargar se vuelve a la sala, pero en ventana | «un televisor que se recarga vuelve a la sala y gira…» |
| R3 | Recorte: que `sala.js` mande listas cortas más su total (dos cifras que pueden separarse) o que mande cuántas caben y corte quien dibuja (elegida) | |
| R4 | Objeciones, abajo | Abajo |
| R5 | `sala.js`, `pantalla2.js` (`CABEN`) y la regla de `tablero.css` que escondía «1 vencido» y la clave de los dos porcentajes de lluvia | `test_en_la_sala_todo_se_lee_de_lejos_y_entra` |
| R6 | Quince mutaciones; todas hacen fallar una prueba | `tablero-vivo.test.mjs` |
| R7 | Con el almacenamiento bloqueado, la sala funciona sin recuerdo | La misma del televisor que se recarga |
| R8 | Visto en Chromium a 1920 × 1080 con todos los niveles y la pausa puesta: nada se corta | Sin prueba: es un informe |

### Decision red team

**Soltar la pausa y cerrar la ventana de detalle a los 15 minutos sin uso.** Alternativas: solo avisar (de noche no hay quien lea
el aviso) o soltarlas a los 30 segundos (nadie alcanza a leer).

1. En una reunión larga la pantalla cambia sola. Trade-off T140; la cabecera lo avisa con su plazo.
2. El movimiento de la propia rotación cuenta como uso. Fixed: solo cuenta el mouse que cambia de lugar, «los controles se guardan a los 4 segundos…».
3. Alguien vuelve en el minuto 14. Fixed: el plazo se cuenta de nuevo, «una pausa se dice en la cabecera…».
4. Se cierra una ventana con algo escrito. Does not apply: el detalle solo se lee.
5. En un equipo compartido, la siguiente persona entra en la sala. Trade-off T141.
6. Sin sesión no hay botón para salir, y la sala recordada sacaba a la gente de las páginas públicas (lo halló la revisión de otro hilo). Fixed: ahí la sala espera, `test_la_sala_recordada_no_saca_a_nadie_de_lo_publico`.

## 2026-12-28 · Consolas y tablero: lo que solo se vio al correr las pruebas en un navegador

Las dos rondas de abajo se escribieron en una máquina sin navegador. Al unirlas con el PR 260 y correrlas en Chromium fallaron
catorce pruebas: dos fallas eran de la página y las demás, de las pruebas o del sitio sintético con que se corrieron.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | **El cuadro vacío.** `close` de un `<dialog>` llega después de cerrarlo. Con «Seguir aquí» y «Atrás» enseguida ya había otra pregunta abierta: ese aviso tardío la vaciaba y quedaba un cuadro en blanco tapando la página. **El minuto que se saltaba.** El turno corre desde que se abre la página y el primer pedido sale al ingresar; como se exigía el minuto exacto, el primer turno no pedía nada y lo nuevo tardaba dos | `test_lo_escrito_no_se_borra_sin_preguntar`, «el minuto se cuenta desde el último pedido…» |
| R1 | Meta: ningún cuadro queda sin contenido, y lo nuevo llega al minuto de ingresar o de volver a la pestaña | Las mismas |
| R2 | La norma HTML pone `close` en la cola de tareas, así que el orden visto es el previsto y no un defecto del navegador | |
| R3 | Turno: aceptar medio minuto (una línea, pero quien ingresa a los 40 s espera 80) o rearmar el turno con cada pedido (elegida: siempre 60 s) | La misma |
| R4 | Más pedidos a la base. Does not apply: rearmar deja un solo turno, nunca más de un pedido por minuto, misma prueba | |
| R5 | `tablero.js` contesta la pregunta al tocar el botón; `consulta.js` rearma el turno con cada pedido | |
| R6 | No rearmar el turno, no soltar el anterior y vaciar el cuadro siempre: las tres fallan | Las mismas |
| R7 | Las pruebas de navegador que esperan un turno fallaban a veces con la máquina cargada: no eran inestables, medían esta falla | `test_una_falla_se_dice_y_conserva_lo_ultimo_valido` |
| R8 | Firefox y WebKit los corre la CI | Sin prueba: es un informe |

## 2026-12-25 · Consolas de carga: no perder lo escrito ni firmar lo que nadie dijo

Hallazgos C4 a C22 de la primera vuelta de personas simuladas (C1, C2 y «Salir» ya estaban). C11 queda en diseño.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Tres causas detrás de casi todo. La vista se reemplazaba sin mirar si había algo escrito ni si la nueva había llegado (C7, C8, C12, C22). Un 409 se leía siempre como «otra persona» (C6). Y lo que la persona dejó a medio hacer se descartaba en silencio: en la consola de lugares eso grababa los lugares equivocados con su nombre (C4) | Los recorridos de abajo: 27 de 31 y 14 de 15 fallan con el código anterior; los que pasan cuidan lo que ya andaba |
| R1 | Meta: nada escrito se borra sin preguntar, ningún envío propio aparece como ajeno, y nada se guarda con lo que la persona no eligió | Los mismos |
| R2 | El servidor ya reconoce un envío repetido (misma revisión siguiente, cuenta, valores y hora): bastaba con no cambiar la hora. HTML: `beforeunload` solo mientras hace falta, porque impide guardar la página para volver rápido | `tablero_envio.test.mjs` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `tablero-guardia.js` (lo escrito y «Atrás»), `tablero-envio.js` (reenvío, choques y valores raros), `lugares.js` y `comun.js` (consola de lugares y las otras dos). En el servidor, solo el título de las columnas de hora del CSV | |
| R6 | 67 mutaciones: ocho sobrevivieron, siete recibieron su prueba y la otra es equivalente (la misma fecha con otra hora del día) | `tablero_recorridos.test.mjs`, `geo_recorridos.test.mjs`, `geo_lugares.test.mjs` |
| R7 | Un reloj adelantado hasta 5 minutos: el servidor guarda su hora y el reenvío ya no es idéntico; se reconoce por cuenta, valores y cercanía. Una lista que llega después de «Salir» se dibujaba en la página ya vacía: ya no | «con el reloj del equipo adelantado, también…», «una lista que llega después de salir…» |
| R8 | Lo que solo ve un navegador (anchos a 320 y 390 px, foco, axe) está escrito en `test_tablero_carga.py` y `test_geo_console.py` y corre en GitHub | Sin prueba: es un informe |

### Decision red team

**Reconocer el envío propio en la consola, sin tocar el servidor.** Alternativas: una clave de idempotencia por envío (cambia
el contrato y la base) o que el servidor acepte cualquier fila igual a la vigente (renovaría la hora de un dato que otra
persona confirmó).

1. Otra cuenta guardó justo lo mismo. Fixed: sigue siendo un choque, y dice «Las dos dicen lo mismo»: «con los mismos valores guardados por otra cuenta…».
2. La misma cuenta en dos equipos. Trade-off T111.
3. La persona corrige antes de reenviar. Fixed: se recuerda lo enviado sin respuesta y la corrección va encima, «si se corrige antes de reenviar…».
4. El reenvío lleva una hora vieja. Trade-off T110.
5. En un lote, otra persona cambia una fila entre los dos envíos. Fixed: se pregunta solo por esa y las demás no se guardan dos veces.

**«Llenar las N que vencieron» con el mismo formulario.** Alternativas: partir de los valores de ayer (un «Guardar» sin leer
renueva todo, que es lo que evita el límite de tres) o solo la confirmación (no sirve el día en que casi todas cambian).

1. Una agencia cerrada pasa a «Abierta» sin que nadie la vea. Fixed: la que estaba distinto de la mayoría empieza sin marcar, con su último valor al lado.
2. La mayoría estaba cerrada, o hay empate, y se elige «Abierta» para todas. Fixed: antes de guardar nombra las que cambian, «La última vez decía «Cerrada» y ahora «Abierta»».
3. Con doscientas, la excepción no se encuentra. Fixed: búsqueda dentro de la lista, que no cuenta como escribir en el formulario.
4. Una sola marca revisa doscientas filas. Trade-off T112.
5. Una inspección no se repite de una sede a otra. Fixed: no se ofrece llenarlas juntas.

**Al guardar con un lugar elegido y sin agregar, sumarlo y preguntar por el que queda.** Alternativas: reemplazar los de antes
(borra uno correcto) o rechazar siempre (un paso más para quien tiene la lista vacía).

1. El lugar elegido precisa el que había. Fixed: lo reemplaza y guarda.
2. El departamento quedó en la lista tras buscar el distrito por nombre. Fixed: no reemplaza al distrito.
3. El nombre es de varios lugares. Fixed: salen como botones; no se elige por la persona.
4. Enter elige una sugerencia y además envía. Fixed: solo agrega.
5. La nota no se ve al vencer la sesión. Fixed: la corrección espera a la misma cuenta.

## 2026-12-25 · Tablero: la pantalla que se queda quieta, y los números que no dicen cuáles

Los demás hallazgos de la primera vuelta de personas simuladas: T1, T2, T6 a T16, T18 y T19.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Dos causas repetidas. Una: nada corría si no llegaba una respuesta (ni la hora, ni el siguiente pedido, ni la salida). Otra: un resumen que cuenta y no deja ver qué contó (fuentes, vencidos, medidas, cajeros, cierres). La salida que calla un error ya se había arreglado en las consolas y no aquí | Las pruebas de abajo fallan con el código anterior |
| R1 | Meta: con el servidor caído, colgado o con la sesión vencida, la pantalla dice de cuándo es lo que muestra; y todo número se puede abrir | `test_tablero_vivo.py` |
| R2 | La API responde 401, 409 `otraCuenta` y 503 (`functions/_lib/tablero.js`); la marca de salida pendiente es la de `public/admin/salida.js`. Los nombres y unidades se tomaron del documento que arma el programa con las capturas del 24 de diciembre, no de los ejemplos | «la marca de salida es la misma de las consolas» |
| R3 | Rutas comparadas, abajo | Abajo |
| R4 | Cinco objeciones por decisión, abajo | Abajo |
| R5 | Nuevos: `espera.js` (plazo), `salida.js`, `avisos.js`, `redibujo.js`, `cifras.js` (cómo se dice un número y su cambio) y `fuentes.js` (qué hay detrás de la franja) | `tablero-vivo`, `tablero-cifras` y `tablero-listas.test.mjs` |
| R6 | 81 mutaciones a mano; seis sobrevivieron al principio. Una mostró que el reloj de prueba vencía el plazo antes de entregar la respuesta, y tres pruebas de la salida pasaban por eso: se corrigió. Ahora mueren todas. Sin navegador en esta máquina, se corrió `app.js` entero con un documento de mentira y se estimó el alto con las medidas de DejaVu Sans, la letra más ancha de la CI: «Cómo amaneció», 489 de 569 px de filas; «Lo que viene», 743 de 768 (752 antes) | `test_un_mal_dia_cabe_en_una_vista_sin_texto_cortado`, con todos los niveles nuevos y seis propuestas vencidas |
| R7 | Un campo nuevo del contrato interno que ninguna pantalla lea hace fallar una prueba | «cada campo que el contrato interno pide cambia algo en alguna pantalla…» |
| R8 | Informe en el PR. No se vio en un navegador: lo confirma la CI | Sin prueba: es un informe |

De paso aparecieron tres fallas que nadie había contado: una misma lectura repetida decía «igual que hace 0 días»; «desde ayer»
acompañaba a datos que no eran de hoy; y un reporte de seguridad vencido contaba dos veces en «Datos internos vencidos».

### Decision red team

**Redibujar comparando elementos.** Alternativas: guardar y devolver el desplazamiento, el foco y lo abierto después de rehacer
todo (cada cosa nueva que se pueda abrir o desplazar habría que recordarla, y la selección de texto se pierde igual) o no
redibujar si el HTML es el mismo (la hora de impresión cambia cada minuto: nunca es el mismo).

1. Dos elementos distintos se toman por el mismo y uno hereda lo abierto del otro. Fixed: cada tema lleva su `data-tema`, «al elegir otro tema el enlace sigue con el foco y el tema nuevo sale plegado».
2. Una fila que cambia de lugar pierde el foco. Fixed: se busca por su clave, «si el elemento con foco cambió de lugar, el foco lo sigue».
3. Cuesta más que rehacer. Does not apply: armar el texto toma unos 20 ms con el documento de 1 368 indicadores, y se compara una vez por minuto.
4. Una ventana abierta no se pone al día. Gap: queda como al abrirla, igual que antes; sus filas llevan su hora.
5. Un aviso que se relee cada minuto cansa a quien usa lector de pantalla. Fixed: «no llega nada nuevo desde…» cambia por hora, no por minuto.

**Insistir en la salida.** Alternativas: un botón «Cerrar otra vez», como en las consolas (en un televisor no hay quien lo apriete),
o dar la sesión por cerrada al vaciar la página (es lo que hacía, y recargar la devolvía).

1. Insistir cierra la sesión de quien entró después. Fixed: ingresar borra la marca y corta el cierre en camino; si la borró otra pestaña, se deja de insistir; y el pedido lleva la cuenta, así que el servidor no cierra la de otra.
2. Al recargar no se sabe de qué cuenta era. Trade-off T116: se cierra la que haya, porque la marca solo está si nadie ingresó después.
3. El almacenamiento está bloqueado. Trade-off T116: se insiste mientras la página siga abierta.
4. El servidor responde 409 por otra cosa. Fixed: solo cuenta como cerrada con `otraCuenta`.
5. Se cuelga al salir y lo interno sigue a la vista. Fixed: se oculta antes de pedir nada, `test_si_el_servidor_no_cierra_la_sesion_recargar_no_la_devuelve`.

**Decir qué subió desde ayer.** Alternativas: comparar el nivel de toda la fila con el de ayer (faltan los lugares que ayer estaban
en rojo y hoy ya no vienen en la lista: diría «nuevo» de más) o marcar solo el titular (no dice desde qué nivel).

1. Se compara mal la escala de cada fuente. Fixed: los avisos van de 1 a 4 y las estaciones de −1 a 3, «ríos y quebradas: la escala de las estaciones empieza en 0».
2. Un lugar sin dato de ayer se toma por nuevo. Fixed: sin dato no se dice nada, «no hubo corte de ayer».
3. A las 23:00 «ayer» eran dos días. Fixed: se cuentan días de Lima, no horas.
4. El ENFEN y los distritos nuevos quedan sin marca. Trade-off T117.
5. Alarga la fila. Fixed: ocupa el lugar del cambio de la cifra, y el peor caso cabe.

**Menos filas en la sala.** Alternativas: agrandar todo (se desborda) o partir cada pantalla en dos y rotar cuatro (dos minutos para
volver a ver el titular de una).

1. Lo que no entra es lo grave. Fixed: van primero las de más nivel y una línea dice qué niveles quedaron fuera.
2. Los controles se esconden y nadie sabe salir. Fixed: vuelven con el mouse o una tecla, y Escape también termina el modo.
3. El cambio de pantalla mueve el contenido debajo del mouse y los controles parpadean. Fixed: solo cuentan los movimientos que cambian de lugar.
4. Se imprime desde la sala y faltan filas. Fixed: la hoja las lleva todas.
5. Un televisor de otra forma corta algo. Trade-off T120: se probó a 1920 × 1080; en 1366 × 768 y 3840 × 2160 solo está estimado.

## 2026-12-28 · Un día que el SENAMHI reemplazó por otro aviso no cuenta

Se halló al comparar el sitio con la lista y los mapas del SENAMHI, después de publicar los avisos que faltaban.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El 541, «(ACTUALIZACIÓN DEL AVISO 540)», reemplazó los días 28 y 29 del 540, y el sitio usaba los dos. Con la lista y los mapas reales, para el 29 daba a 274 distritos más nivel que el SENAMHI, a Ica amarillo en vez de nada y a Cusco naranja en vez de amarillo (solo lluvia). El 28 no cambiaba ningún departamento | `test_the_days_that_another_warning_replaced_are_painted_by_the_other_one` falla sin el cambio |
| R1 | Meta: cada día se pinta con el aviso que el SENAMHI tiene publicado para ese día, y la ficha lo dice. Puertas: G1, G2, G4 y G7. Roles: DOM, QRE y ADV | La misma |
| R2 | El estado está en `pub`, por mapa: en los 599 mapas de los avisos 331 a 542 hay 585 con 1 o 3 (publicado, a veces los dos en un mapa), 8 con 4 (los avisos 425, 430 y 455 enteros; la tabla titula el 455 «(AVISO CANCELADO)») y 6 con 5: el 515 entero, dos de los tres días del 540 y el último del 451. La lista no lo dice: da el 540 «Vigente» hasta el 29 | Consulta al GeoServer del 28-12-2026; `servicio-avisos-20261228.json` |
| R3 | Tres decisiones, abajo | Abajo |
| R4 | Las objeciones, abajo | Abajo |
| R5 | `enso/avisos_cerrados.py`, con su etiqueta en el mapa y su regla en el Boletín. En el mismo cambio vuelven cinco cuidados que se perdieron al reescribir los dos PR anteriores: un mensaje de «en este momento» no agranda el aviso que cita; un mensaje que solo el mapa reconoce no sale aparte; un número mal escrito no pide miles de mapas; un mensaje dañado de la publicación anterior no detiene la corrida; y un aviso con el fin antes del comienzo no desaparece | `tests/test_avisos_cerrados.py`, `tests/test_avisos_directos.py`, `tests/test_idesep.py`, `tests/js/alertmap.test.mjs` |
| R6 | Con la lista y los mapas reales, el 28 no cambia ningún departamento y el 29 solo Ica y Cusco. Si los mapas del 541 no se leen, los 19 departamentos del 28 siguen pintados. Tres revisiones independientes: las dos de la primera versión pidieron diez cambios (dejaba días sin ningún aviso, repetía el 540 si faltaba la lista, y decía la cancelación en otros departamentos), y la de la segunda, cinco más (objeciones 8 a 10). Fallas puestas a propósito: cada una que ninguna prueba notó recibió la suya | Cifras en el PR |
| R7 | Si los mapas no responden, el aviso de la lista vuelve a regir todos sus días hasta la corrida siguiente (T151); si no responden los del aviso nuevo, el día reemplazado sigue pintado y se anota (T152). Sin la lista, los de la publicación anterior conservan sus días. El flujo del correo en n8n aún no conoce la regla nueva: la suma el PR 321, que ya lo cambia, para importarlo una sola vez | `test_without_the_list_the_next_run_keeps_the_same_days_and_says_it_once`, `test_a_replaced_day_stays_while_the_new_warning_is_not_seen` |
| R8 | Informe en el PR | Sin prueba: es un informe |

### Decision red team

**Quitar cada día cerrado según el estado de su mapa.** Alternativas: leer el título («ACTUALIZACIÓN DEL AVISO 540»), que no dice qué
días y no está cuando el aviso nuevo solo tiene mapas; o, donde dos avisos del mismo peligro coinciden, usar el más nuevo, que
quitaría avisos que el SENAMHI mantiene a la vez (el 537 y el 541 rigen los dos el 28).

1. Un estado nuevo quita avisos en vigor. Fixed: solo 4 y 5 cierran un día, `test_a_state_that_is_not_cancelled_or_replaced_never_takes_a_day_away`.
2. El primer día sigue publicado y se cierra el aviso entero, o al revés. Fixed: `test_each_day_is_closed_on_its_own`.
3. Un mapa con el dibujo viejo y el corregido pinta los dos. Fixed: `test_a_map_with_an_old_drawing_and_its_correction_paints_only_the_correction`.
4. «Cancelado» se lee como que pasó el peligro, cuando sigue en otro aviso. Fixed: se dice «Reemplazado», y no va en el correo inmediato, `test_the_bulletin_says_once_that_a_warning_was_closed`.
5. Un aviso de los mapas que se canceló desaparece sin explicación. Fixed: queda hasta su fin, dicho, `test_a_warning_found_on_its_maps_is_not_in_force_on_its_closed_days`.
6. El boletín del COEN trae los días completos y sale junto al de los mapas. Fixed: `test_a_message_of_a_closed_warning_is_one_entry_with_the_same_days` y, si la lista falla en la corrida siguiente, `test_a_message_with_all_the_days_repeats_the_warning_that_lost_some`.
7. El Boletín dice que terminó en los departamentos del título, y no en los que pintaba. Fixed: `test_a_warning_closed_whole_is_told_where_it_was_painted`.
8. El SENAMHI vuelve a publicar un día, o cancela los que quedaban. Fixed: `test_each_run_starts_again_from_what_senamhi_said`, y el Boletín dice las dos cosas, `test_a_day_that_ends_the_warning_today_is_told_as_a_cancellation`.
9. Solo queda un día de nivel 1, sin zonas, y el sitio pinta los departamentos del título en rojo. Fixed: ese aviso está cerrado, `test_a_warning_left_only_with_days_without_zones_is_closed`.
10. Sin la lista, un aviso que perdió días suelta sus mensajes o toma los de otro. Fixed: `test_without_the_list_a_warning_keeps_its_messages_after_its_last_day`, `test_a_telegram_message_is_matched_with_all_the_days_of_a_warning`.

**Un día reemplazado se quita cuando ya se ve el aviso que lo reemplaza.** Alternativas: quitarlo siempre, que era la primera
versión; o leer en el título del aviso nuevo a cuál actualiza, que falta cuando el aviso solo está en sus mapas.

1. Los mapas del aviso nuevo no se leen y nadie pinta esos días. Fixed: `test_a_replaced_day_stays_while_the_new_warning_is_not_seen`; lo halló la primera revisión: con el 541 ilegible, 0 departamentos en vez de 19.
2. Otro aviso del mismo día y del mismo fenómeno pasa por el que reemplaza: el 542, en Arequipa, Moquegua y Tacna. Fixed: se compara qué distritos cubre, `test_the_new_warning_covers_at_least_half_of_the_districts`. En los seis días reemplazados de los avisos 331 a 542, el que reemplaza cubre del 80 al 100 % y los demás, 3 % o menos.
3. El aviso nuevo también se reemplaza o se cancela. Fixed: `test_a_new_warning_that_was_replaced_or_cancelled_in_turn`.
4. El día sigue pintado y nadie se entera. Fixed: incidencia `idesep-replaced-unseen`, `test_the_record_says_which_days_wait_for_the_new_warning`.

**El nivel del aviso sigue siendo el de la lista.** Alternativa: el más alto de los días que quedan.

1. La ficha dice «Rojo» y nada se pinta de rojo. Gap: T150; el nivel de cada distrito es el de su día.
2. El sitio y la página del SENAMHI dicen niveles distintos del mismo número. Fixed: no cambia, `test_the_days_that_another_warning_replaced_are_painted_by_the_other_one`.

## 2026-12-26 · Incidencia 288: distinguir el boletín hidrológico del COEN del aviso del SENAMHI

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | En [#288](https://github.com/PillB/observatorio-enso-peru/issues/288) se comparaba el PDF naranja del boletín 1960 (aviso **1967**, río Chillón, estación Pariacancha) con el aviso 1960 de la capa (amarillo, río Rímac, estación San Mateo). El mismo error ocurre con el boletín 1647: su aviso es 1654 | Con el código anterior `read` devuelve el umbral, pero no el identificador; `cross_level` usa el número del titular |
| R1 | Distinguir los números sin suprimir conflictos de un mismo aviso. No tocar fuentes, permisos, flujos de publicación ni histórico de solo anexar. DOM/QRE/ADV pendientes de revisión independiente | `test_coen_bulletin_1647_is_senamhi_notice_1654_not_1647` |
| R2 | [PDF público archivado](https://github.com/PillB/observatorio-enso-peru/blob/data-peru/files/1aa941052302afdc.pdf), SHA-256 `1aa941052302afdc8564b481d76833b023e2a012b3b375bbbd1a8478c84204db`; [capa archivada](https://github.com/PillB/observatorio-enso-peru/blob/data-archive/sources/news-senamhi-hidrologicos/2026-12-25-15bc2bd1b389.json). En el texto de pypdf la VIGENCIA precede al encabezado AVISO N°1967 | Reproducción local del PDF: antes únicamente umbral naranja, después `hidroNum=1967`; cinco PDF de octubre en fixtures: 1654, 1652, 1656, 1667, 1704 |
| R3 | Alternativa 1: comparar el número del boletín (antes: 1647 y 1960, equivocado en ambos casos); alternativa 2: ignorar diferencias de colores (pierde un conflicto real); elegida 3: leer el identificador explícito, no cruzar si falta. Las dos fuentes del nivel se siguen cruzando cuando hay identidad | Prueba de 1647/1654 y del conflicto auténtico del 1654 |
| R4 | Cinco objeciones abajo | Pruebas correspondientes |
| R5 | `hazardparse`, `documentos`, `severity`: titular explícito solo con ID confirmado, caché v4 relee los hidrológicos; se conserva lectura anterior si falla la descarga (sin atribuirle el número del boletín). Se mantiene el tipo en-curso | Pruebas de RSS, caché y PDF |
| R6 | Pruebas directas de módulos relevantes sin pytest (no instalado); el CI debe ejecutar la suite completa y los recorridos de navegador. Veredicto de complejidad en el PR | Pruebas con la respuesta archivada y las guardias de octubre |
| R7 | Si no hay ID o hay dos explícitos contradictorios, no se cruzan; conservar las alertas conocidas sin asignarles otro número. El RSS con número inequívoco sigue funcionando | `test_ambiguous_or_missing_pdf_identity_is_not_guessed`, `test_rss_and_pdf_with_different_explicit_identifiers_are_not_combined` |
| R8 | Pendiente validación en CI y publicación posterior; no se cierra #288 solo por este cambio | Sin prueba: informe |

### Decision red team

1. Un RSS que solo repite el número de boletín podía tomar el umbral de otro río. Fixed: `test_unconfirmed_notice_never_borrows_the_level_of_its_coen_bulletin`.
2. La VIGENCIA puede preceder a AVISO en pypdf. Fixed: fixture real 1647/1654 y caso archivado 1960/1967; el identificador se lee por el encabezado independiente.
3. Un conflicto real del mismo aviso puede quedar oculto. Fixed: `test_coen_bulletin_1647_is_senamhi_notice_1654_not_1647` también exige el conflicto del 1654 con la capa naranja.
4. Una relectura sin copia del Perú podía perder un umbral ya leído. Fixed: `test_failed_identity_migration_keeps_the_last_valid_pdf_but_not_the_false_number`.
5. El PDF o el RSS pueden dar identificadores contradictorios. Fixed: no se cruzan ni se atribuye el PDF a la nota, `test_rss_and_pdf_with_different_explicit_identifiers_are_not_combined`. Gap: se desconoce cuál documento corresponde hasta obtener nueva evidencia; no se inventa el número.
6. La misma presunción existe en los avisos meteorológicos que solo dan número de boletín; la lógica de tabla y mapas tiene reglas propias. Gap: fuera de este cambio hidrológico; no modificar sin verificar fuentes y pruebas de dicha familia.

## 2026-12-28 · Una prueba contaba de menos los avisos por zonas y detuvo la publicación

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La corrida 52306283514 se detuvo en `test_resumen_says_the_alerts_of_the_last_place_and_agrees_with_mi_zona`: el Resumen y Mi zona contaban 25 avisos y la cuenta aparte de la prueba, 24 | El registro de la corrida |
| R1 | Meta: la prueba aplica la misma regla que Mi zona. Puertas G0, G1 y G2 | La de R5 |
| R2, R3 | No aplican: no cambia ningún dato ni se elige entre opciones | Sin prueba |
| R4 | ¿Y si el error era del sitio? No: Mi zona cuenta también los distritos de los mapas por zonas (`touches`, desde el 18-12-2026), y la prueba solo los lugares del texto. Que esa sea la diferencia de hoy se dedujo del código: los datos de la corrida no se guardaron | Sin prueba: es lectura |
| R5 | La cuenta de la prueba mira también `detail.zones` | `test_a_warning_by_zones_touches_the_departments_of_its_maps` |
| R6 a R8 | Solo cambian pruebas; el sitio queda igual. Informe en el PR | La siguiente publicación |

## 2026-12-27 (Lima) · CI #283: importar NumPy en la suite que lo instala

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | [CI general relanzado](https://github.com/PillB/observatorio-enso-peru/actions/runs/51792955011/job/161196470525): 3643 aprobadas y error de recolección al importar NumPy. [Estaciones](https://github.com/PillB/observatorio-enso-peru/actions/runs/51792955102/job/161196472448) instala los extras, comprueba importaciones y aprobó 393 pruebas. | Traza exacta de `test_estaciones_registro.py:20`. |
| R1 | Conservar la separación establecida de extras; la prueba de registro debe ejecutarse cuando las dependencias están presentes y no caer antes del guard previsto cuando faltan. | Mismo patrón en `test_estaciones.py` y `test_estaciones_fallas.py`. |
| R2 | Se contrasta `requirements-dev.txt`, `requirements-estaciones.txt` y el workflow de estaciones; no se agrega una dependencia pesada al pipeline principal. | Job especializado importa explícitamente h5py y NumPy antes de pytest, de modo que no puede aprobar sin ellos. |
| R3 | Usar el objeto que devuelve el guard existente en vez del import directo anterior; no se modifica configuración ni se introduce un skip nuevo. | Preambulo local sin extras: viejo ModuleNotFoundError; nuevo activa el guard previsto. Con módulos de ensayo presentes, `np` es exactamente el mismo objeto. |
| R4 | Sin NumPy, NumPy presente, h5py ausente, extras instalados, rotura de importación y pérdida de cobertura: el trabajo especializado conserva su comprobación obligatoria. | El resultado previo de las 393 pruebas no sustituye el CI del nuevo commit. |
| R5 | Un cambio de orden/asignación en el módulo de pruebas; sin cambiar aserciones, fuentes ni datos. | Diff de dos líneas. |
| R6 | Reproducción de preámbulo rojo→guard y compilación Python. No se dispone de pytest/NumPy/h5py local, no se afirma una corrida local completa. | Nuevas corridas general y especializada. |
| R7 | La suite de estaciones sigue siendo obligatoria cuando cambia el módulo; no se reduce ni el conjunto ni el criterio de pruebas con extras. | Revisar cantidad y resultado del trabajo especializado. |
| R8 | CI por SHA pendiente; no se fusiona, publica ni actualiza el archivo de datos. | Expediente #283. |

## 2026-12-26 · CI de la consola de lugares: búsqueda con un histórico grande (PR 287)

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Cuatro corridas de observatory fallaron en `test_only_the_admin_gets_buttons_on_an_official_warning`: [51792060092](https://github.com/PillB/observatorio-enso-peru/actions/runs/51792060092), [51796908521](https://github.com/PillB/observatorio-enso-peru/actions/runs/51796908521), [51853894973](https://github.com/PillB/observatorio-enso-peru/actions/runs/51853894973) y [51881655237](https://github.com/PillB/observatorio-enso-peru/actions/runs/51881655237). El [CI del PR 287](https://github.com/PillB/observatorio-enso-peru/actions/runs/51878088938) pasó. Sin embargo, la espera por títulos literales presupone algo que `matches()` no garantiza | El modelo de la búsqueda anterior falla con «Aviso hidrologico en Ancash» al buscar «Aviso hidrológico en Áncash» |
| R1 | Mantener las pruebas de permisos y paginación, sin ampliar plazos ni quitar controles. QRE y SEC, revisión independiente pendiente | `test_search_finds_the_official_warning_in_a_large_history` |
| R2 | `matches()` normaliza las tildes y busca también en medio y lugar. La búsqueda tiene una espera de 150 ms y `render()` reemplaza las tarjetas | Lectura del código y prueba local del filtro y la paginación reales con 2.500 notas sintéticas (53 resultados) |
| R3 | Esperar una coincidencia literal falla cuando el título cambia de tilde o coincide el medio. Una pausa fija supone un tiempo de máquina. Se eligió esperar a que desaparezca una marca de la tarjeta anterior usando `Locator.evaluate` y `expect(...).to_have_count(0)`, sin depender del contenido de los títulos | Simulación local de las dos rutas; la anterior falla, la nueva llega a la nota 2.500 |
| R4 | Ver las cinco comprobaciones de la decisión, abajo | La prueba del histórico sintético |
| R5 | Cambios solo en `tests/test_geo_console.py`, con una prueba de búsqueda sobre datos sintéticos. Se mantiene el cambio de paginación del PR | Compilación de Python y `git diff --check` |
| R6 | 40 pruebas Node de la API de lugares y 85 de n8n pasaron. `node n8n/build.mjs --check` y el techo de complejidad pasaron. Se comprobó el error de la búsqueda anterior con una simulación; no equivale a Playwright | No se pudo instalar pytest ni Chromium en el entorno local. La suite offline y el navegador quedan para GitHub CI |
| R7 | Se prueba un histórico de 2.500 notas donde el aviso oficial queda al final, hay 51 títulos sin tildes y coincide un medio. Si «Ver más» no agrega tarjetas, la prueba falla en ese toque | `test_search_finds_the_official_warning_in_a_large_history`; guardia sin avance verificada en la simulación |
| R8 | No se modifica el código de producción, los workflows, las fuentes ni los permisos. La publicación sigue pendiente de validar el PR y de la decisión del propietario | Sin prueba: informe |

### Decision red team

Esperar la sustitución de la tarjeta marcada en la prueba, manteniendo la búsqueda normal de la interfaz. Alternativas: esperar títulos idénticos (la normalización y el medio invalidan esa suposición) o esperar un plazo fijo (depende de la máquina).

1. Títulos con y sin tilde pueden coexistir. Fixed: la nueva prueba incluye 51 coincidencias sin tilde; la simulación local prueba que el filtro real las devuelve.
2. Una coincidencia puede venir solo del medio. Fixed: la nueva prueba incluye una nota cuyo título no contiene la consulta, pero su medio sí.
3. El resultado buscado puede estar tras una página de coincidencias. Fixed: la prueba exige las 53 tarjetas y que el aviso aparezca al final.
4. Un botón que no agrega tarjetas podría dejar la prueba esperando indefinidamente. Fixed: la guardia comprueba que cada clic avance; la simulación falla al quitar el avance.
5. Un navegador con CSP puede rechazar la evaluación de JavaScript o no completar la actualización. Gap: el recorrido real se debe comprobar en CI; se usa la API `Locator.evaluate` para marcar el nodo y las expectativas de Playwright para esperar la sustitución, sin `wait_for_function`.

## 2026-12-26 · Memoria de desastres: no contar tuberías o ganado como viviendas o personas

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `public/assets/historico/eventos.zip`, SINPAD 268372 (San Luis, Áncash) contiene 5 000 viviendas destruidas. El [reporte COEN 10456, p. 2](https://portal.indeci.gob.pe/wp-content/uploads/2026/08/REPORTE-COMPLEMENTARIO-N.%C2%BA-10456-13AGO2026-INCENDIO-FORESTAL-EN-EL-DISTRITO-DE-SAN-LUIS-%C3%81NCASH-3.pdf) muestra 5 000 **metros de tubería destruida**, 5 viviendas afectadas y ninguna columna de vivienda destruida | `test_irrigation_and_livestock_are_not_housing_or_people` falla antes del cambio |
| R1 | Mantener las unidades de la fuente; no publicar números por proximidad si el encabezado corresponde a otro sector. DOM, QRE y ADV pendientes de revisión independiente | La prueba anterior y `test_cattle_deaths_are_not_human_deaths_but_real_human_deaths_are_counted` |
| R2 | Se leyó visualmente la tabla original de la p. 2; la prueba recrea su disposición con números sintéticos, no afirma disponer de su extracción `pdftotext -layout`. Tres textos de PDF reales de octubre están en fixtures | Las tres pruebas de tablas de COEN en `test_coen_pdf_sections` |
| R3 | Comparación: limitar la cifra por magnitud perdería impactos grandes reales; corregir solo un registro deja el lector defectuoso. La tabla sintética antes da 4 321 viviendas destruidas (tubería) y 10 afectadas (incluye ganado), luego no informa destruidas y da 3 afectadas, las correctas de la tabla | Prueba independiente de la cantidad, con sectores distintos |
| R4 | Cinco objeciones abajo | Pruebas |
| R5 | Reconocer infraestructura de riego y rubros pecuarios como sectores no catalogados. No heredar un grupo vecino si el encabezado explícito pertenece a esos sectores; cobertura natural dañada sigue en hectáreas | `test_coen_damage_columns.py` |
| R6 | Cuatro pruebas nuevas directas y tres tablas existentes pasan; las dos reproducciones fallan antes. Techo de complejidad: 14 115 funciones, ninguna subida. CI completo pendiente (pytest no disponible localmente) | Resultados locales |
| R7 | Hay otros registros sospechosos (270277 Puno, 272394 Alto Pichigua); no se corrigieron sus cifras sin contrastar los PDF. La asignación por proximidad sigue siendo aproximada, requiere auditar todas las tablas y reconstruir el catálogo a partir de las fuentes públicas | Gap |
| R8 | Este cambio es del lector, no del catálogo ya generado. No se alteran datos de producción, no se despliega ni se dispara la cosecha. Tras validar CI, regenerar en un entorno autorizado y auditar las diferencias de impactos y agregados antes de publicar | Sin prueba: informe |

### Decision red team

1. Tuberías en metros vecinas a viviendas: Fixed: prueba de San Luis sintética con 4 321 m que no se cuentan como vivienda.
2. Ganadería afectada, perdida o fallecida vecina a personas: Fixed: prueba de San Luis y `test_cattle_deaths_are_not_human_deaths_but_real_human_deaths_are_counted`.
3. Eliminar todas las muertes o viviendas sería igualmente incorrecto: Fixed: estas dos pruebas conservan personas fallecidas y viviendas afectadas reales de sus tablas; `test_unknown_column_does_not_inherit_from_housing_when_leaf_is_irrigation` mantiene viviendas colapsadas.
4. Cobertura natural y cultivos sí se cuentan en hectáreas según el esquema; vías en metros se convierten a km. Fixed: `test_agropecuary_crop_and_road_meters_keep_their_own_units` y los fixtures existentes.
5. Otros encabezados o columnas ambiguos pueden fallar: Gap: no se dispone de los textos de todas las tablas del catálogo aquí; comprobar el rebuild completo y revisar las cifras sospechosas independientemente.

### Segunda ronda de #298: contraste real, lector por columnas

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0–R1 | La primera versión pasó CI, pero al hallar los textos reales en la rama `claude/project-thread-mdqflz` se repitió la lectura: San Luis correcto, Puno confunde 119 afectados con fallecidos y Alto Pichigua confunde 16 afectados con fallecidos. No se integra esa versión. | Tres fixtures de incendios oficiales; dos fallan en `289cd9f`. |
| R2–R3 | Comparados el lector de proximidad y el lector por columnas del [commit bcae088](https://github.com/PillB/observatorio-enso-peru/commit/bcae0883bbe90f528a0d4f611a4e0411b3e1788a). El segundo exige correspondencia entre estados, unidades y columnas, y rechaza ambigüedades; seis PDF reales contrastados (6/6 del nuevo lector; en los tres incendios, 1/3 del anterior frente a 3/3). | Transcripciones independientes, pruebas `test_coen_real_columns.py`. |
| R4–R5 | Se reutiliza el lector existente sin incorporar otros trabajos ni flujos temporales; el adaptador mantiene el contrato de daños, omite unidades desconocidas y deja en la descripción constancia de cuadros no leídos. | Cinco controles abajo. |
| R6 | 67 casos de prueba ejecutados mediante un arnés local sin pytest; ningún fallo; incluyen los dos conjuntos de transcripciones (500 reportes). No es la suite completa. El algoritmo de trinquete del repositorio confirma que `_column` y el lector antiguo ya no requieren baseline y `coen` baja de 32 a 31; sin funciones nuevas por encima de 10. | CI completo y revisiones pendientes; no se alteran techos ni ajustes de infraestructura. |
| R7–R8 | El [artefacto 17836361766](https://github.com/PillB/observatorio-enso-peru/actions/runs/51751113653) de la otra rama da las tres filas corregidas; no se publica ese artefacto por provenir de otra revisión y contener cambios de enlace. Reconstruir desde el commit integrado, auditar los tres SINPAD y agregados, cotejar fuentes y pasar todas las puertas antes de publicar. | Pendiente reconstrucción y validación del sitio; DOM/QRE/ADV no revisados independientemente. |

### Decision red team de la segunda ronda

1. Dos estados separados por un espacio se leen como uno: Fixed: `test_each_figure_lands_in_its_column` (Puno y Alto Pichigua).
2. Una tubería, ganado o un rubro desconocido hereda la columna vecina: Fixed: San Luis y `test_a_topic_the_reader_does_not_know_never_becomes_the_one_next_to_it`.
3. Una unidad ausente se anuncia como hectáreas o kilómetros: Fixed: `test_unlabelled_crop_unit_is_not_published_as_hectares`; se conserva la cifra solo con unidad reconocida.
4. Una tabla incompleta o dos lecturas incompatibles parecen daños nulos: Fixed: `test_a_table_that_is_not_understood_is_left_blank_and_says_why` y `test_unread_table_is_explicit_in_the_candidate_description`.
5. El avance corrige solo los ejemplos mirados: Fixed: prueba de las transcripciones independientes de 140 y 360 reportes; Gap: auditoría del catálogo y atribución entre reportes aún pendiente.

Las pruebas directas a `_damage_column` de la primera ronda se sustituyen por pruebas de comportamiento del lector completo. Se especifica (ha) en la tabla sintética para no asumir la unidad omitida.

## 2026-12-25 · Pluviómetros que marcan cero y ríos que se desbordan

Encargo del propietario: hallar las estaciones que marcan cero mientras llueve a su lado, y comparar el umbral rojo de cada
río con el caudal en que de verdad se desbordó. Método, cifras y red team en
[estaciones-y-rios.md](estaciones-y-rios.md); lo que se pierde, en
[T300 a T308](rondas/2026-12-28-pluviometros-dos-versiones-en-una.md#compensaciones). No abre G4: no cambia nada en el sitio.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | De las fallas de `AGENT.md` sección 6 se repiten dos: una fuente que cambia de forma, y un hueco leído como cero. Las dos caben aquí | 33 cambios simulados en la fuente (`test_estaciones.py`, sobre `tools.deriva_tablero`), y `test_la_estacion_que_no_reporta_es_un_hueco_y_no_un_cero` |
| R1 | Meta: señalar un cero dudoso con sus pruebas, sin pasar de 1 en 50 sanos en 75 días donde llueve cada quincena; y para cada río, el desborde con menos agua que se pueda probar. Puertas: G0, G1, G1b, G2, G3a, G3b, G5, G6 y G7, y G9 tras unirlo. Roles: ARC, QRE, SEC, PRL, ADV, DOM y DSV | `test_encuentra_pluviometros_trabados_a_proposito_y_deja_en_paz_a_los_sanos` y `test_el_numero_sale_del_desborde_confirmado_mas_bajo_del_mismo_tramo` |
| R2 | El SENAMHI deja 15 días de lluvia diaria en su servidor de mapas, sin fecha y con dos aparatos mezclados en unos 20 sitios. Para los ríos se leyeron 266 crecidas con fecha, y luego otras cuatro veces; los rojos, dos veces por separado | `test_reparte_recupera_a_quien_pertenece_cada_valor`, `test_cada_desborde_afirmado_tiene_fuente_propia` y `test_los_rojos_coinciden_con_la_tabla_guardada_de_la_ana` |
| R3 | Pluviómetros: la suma de sorpresas contra dos reglas publicadas, con las mismas fallas. Quién es cada aparato: no guardar la noche si faltan códigos contra un registro propio, con las mismas 16 noches malas. La primera ruta guarda 0 de 539 valores nuevos cuando faltan códigos; la segunda, de 410 a 539 en 11 casos, y en los otros 5 falla y lo dice. Ríos: en El Tigre el caudal ordena las crecidas mejor que el rojo, con 10 a 16 desbordes por corte; una curva sobre ese caudal, como probabilidad, no gana nada, y se descartó publicarla | `test_las_reglas_publicadas_llevan_su_medida`, `test_tras_una_noche_mala_y_una_buena_el_archivo_es_el_de_siempre` y `test_lo_publicado_de_el_tigre_se_rehace_desde_los_datos` |
| R4 | Tres decisiones con cinco objeciones cada una. La que más cambió: si la fuente publica ceros en todo el país, el error del modelo **baja**. Hubo que comparar la red entera con el satélite | `test_si_la_fuente_publica_ceros_en_todo_el_pais_se_dice` |
| R5 | `enso/estaciones/`, tres herramientas para rehacer los números, dos esquemas, una corrida diaria que guarda en `data-estaciones` y un vigilante que abre un issue | 393 pruebas nuevas |
| R6 | 313 roturas a propósito, y las pruebas las ven todas. La cuenta anterior de los pluviómetros no valía: a la copia le faltaban dos archivos, así que fallaba siempre y toda rotura parecía vista. Ahora la copia sin cambios tiene que pasar primero | Las mismas |
| R7 | Primera revisión, con siete sesiones nuevas de solo lectura: seis vetos. Segunda: cinco. Tercera: uno, el de ARC, y ahí se volvió a R1. Abajo, lo que hallaron. Antes de la cuarta, seis lectores compararon cada frase publicada de los ríos con su fuente, y otros seis trataron de rebatirlos: 99 observaciones, 68 confirmadas | `test_estaciones_registro.py`, `test_estaciones_fallas.py`, `test_estaciones_flujo.py` y `test_documento_estaciones.py` |
| R8 | Informe en el PR. Sin verificar: los rojos de los PDF del servidor del SENAMHI, que ninguna persona vio, y ninguna estación visitada | Sin prueba: es un informe |

**Lo que halló la primera revisión, y cómo quedó:**

- *Señalaba a los secos de verdad.* La suma juntaba muchos días de lluvia poco probable. Ahora solo cuentan los días de 0,5 o
  más. La tasa publicada también dependía de a qué se llamaba «sano», y se publican tres.
- *Las cifras del documento no salían de ningún programa guardado.* Ahora salen de `tools.prueba_estaciones`, y una prueba
  compara cada tabla con sus datos. Lo que se midió una vez sin guardar el código se dice sin cifra.
- *Nadie se habría enterado si la corrida diaria fallaba.* El vigilante abre un issue, y se cierra solo.
- *Los umbrales rojos eran viejos.* De 59 estaciones, 22 tenían otro más nuevo, otro publicado o ninguno.
- *Un «no se desbordó» era de más.* Ninguno de los tres que quedaban se sostuvo.
- *Diez kilómetros o cien eran el mismo tramo.* Ahora cada desborde lleva su distancia, y hay un límite de 50 km.

**Lo que halló la segunda, y cómo quedó:**

- *Una noche sin las capas de sumas dañaba el archivo.* Los 669 aparatos se guardaban otra vez con su nombre, y cada copia,
  a 0 km, le daba la razón al aparato trabado. Lo creó un arreglo de la primera revisión: dejar de pedir tras seis fallas.
  Se arregló solo para ese caso, y la tercera revisión halló otros cuatro.
- *Una falla pequeña que se repite nunca avisaba.* Los avisos pasajeros se ignoraban para siempre. Ahora se cuentan las
  noches: tres de cinco abren un issue.
- *Un desborde con menos agua se escondía por llegar una semana después de otro mayor.* La Capilla, en Mala: 95 m³/s, con el
  rojo en 110. La regla que lo apartaba se quitó, y el texto dice que el río había estado más alto.
- *Se decía «no se sabe si empezó con menos» cuando la nota decía que sí.* Una medida tomada con el agua ya afuera tiene
  ahora su lectura, `antes_de_la_medida`, y no cuenta como que el río aguantó hasta el rojo.
- *El color que dio la autoridad faltaba en la mitad de los casos.* Se volvió a abrir cada página: 135 de 174 lo tienen. Con
  eso cayó un rojo más, el de Tambogrande.
- *Un aparato quedaba en duda con solo dos días de su gemelo.* En las capas del Perú eso pasa el 18 % de las veces. Ahora
  hace falta además la suma de sorpresas.
- *Las notas repetían un «no se desbordó».* Se borraron las que su fuente no decía, y `rios.py` ya no las acepta.

**Lo que halló la tercera, y cómo quedó:**

- *La red se podía guardar dos veces de otras cuatro formas, y sin aviso:* códigos en blanco, con prefijo o en minúsculas, y
  capas de sumas cortadas. El arreglo de la segunda había tapado solo la forma que se vio, así que no se tapó otra: se
  volvió a R1. Un registro propio dice quién es cada aparato, y lo que no calza espera tres noches. Son 16 casos, y ahora
  son una prueba.
- *Repartir los valores de dos aparatos podía no terminar.* Con pocas sumas probaba 2 elevado a 15 repartos por sitio. Se
  reescribió día por día: tarda 0,6 segundos en el peor caso, y da lo mismo que probarlos todos en 300 sorteos.
- *Una fila repetida se tomaba por otro aparato.* Contada una vez, las sumas cuadran en 5.697 de 5.697 semanas.
- *El rojo de Ocoña no decía de quién era.* Los 950 los daba un diario, sin decir quién los fija. Se pasó a comparar con los
  580 del SENAMHI. Fue un error, y lo halló la lectura siguiente.
- *Faltaba el rojo que regía entonces.* En Chosica el COEN usaba 100 m³/s en 2017; hoy son 120. Ahora se guarda y se dice.
- *Dos cifras se medían con los mismos datos del ajuste.* Lo que pasó después de señalar, y los más secos. Rehechas con
  coeficientes que no vieron esos días, casi no cambian: 0,17 en vez de 0,18, y 15,2 % en vez de 15,6 %.
- *Un día que el satélite nunca completa abría un issue.* Se avisaba tres noches, que es justo el límite. Ahora se avisa
  una.
- *Un «no se desbordó» entraba escrito de otra forma.* La lista de formas creció, y queda dicho que no las cubre todas
  (T308).

**Lo que halló la lectura contra las fuentes, y cómo quedó:**

- *El rojo de Ocoña sí tenía dueño.* El mismo diario, un año antes: 950 es «el umbral de alerta roja establecido por el
  Senamhi». Vuelve a compararse con 950, y son 8 las estaciones que se desbordaron con menos agua que su rojo de hoy.
- *«No se sabe» escondía desbordes que constan.* Eran de otro tramo o de fuentes flojas, y el texto no los nombraba. Ahora los
  nombra con su motivo; en total son 27.
- *Un desborde se juntaba con una medida de otro momento.* En ocho casos el agua salió después de medir, y en otros ya había
  salido. Hay una lectura nueva, `despues_de_la_medida`, y una medida así no compite con otra que sí es de ese momento.
- *Se llamaba «rojo» a lo que el boletín llama «caudal crítico de inundación».* En 12 de las 55 estaciones. Se sigue usando
  como rojo, y el texto lo dice.
- *Faltaban un desborde y una crecida en rojo:* Calango, en el río Mala, y el Chicama en 2023. A otros casos les faltaba el lugar
  o la hora. Son 175 crecidas.

**Lo que halló la cuarta, con dos vetos, y cómo quedó:**

- *Una capa de ayer con la fecha de hoy se quedaba en el archivo.* Si se leía cuando solo faltaba renovar la capa 1, entraba
  como el día nuevo, y a la noche siguiente la buena se rechazaba por contradecirla, para siempre. Ahora esa capa no entra.
- *Al cambiar de código, un aparato guardaba dos veces los días que ya tenía.* La espera de tres noches solo lo demoraba. Ahora
  trae los días posteriores al último guardado en ese lugar.
- *El mismo código en dos lugares mezclaba dos aparatos.* Se queda el que está donde siempre, y se avisa (`codigo_repetido`).
- *Un código viejo dejaba sin dato a los dos aparatos del sitio por unas 16 noches.* Seguía solo en las sumas de semanas pasadas.
- *Tras dos semanas sin corrida, la fecha no se podía saber.* Ahora la da el satélite.
- *En Puente Huancané se leía «no se sabe», y en marzo de 2025 hubo 85 viviendas inhabitables en la provincia.* La prensa dice que
  fue el Ramis. Se nombra, y se dice que es de otro río.
- *Nueve desbordes que no se cuentan daban una medida de otro momento sin decirlo.* Ahora dicen si el agua salió antes o después.
- *Dos rojos se atribuían a diarios que no los daban.* Chosica y La Ardilla salen de la tabla de la ANA.
- *Dos frases no tenían enlace.* Una lo tiene ahora, y la otra se quitó.

**Lo que halló la quinta, solo sobre esos arreglos, y cómo quedó:**

- *El arreglo de la capa vieja podía correr un día el archivo entero.* Tras una noche perdida, si la capa 1 ya era nueva y las demás
  de ayer, el día quedaba mal. Desde entonces cada noche se rechazaban más capas buenas, y a las dos semanas todo iba un día atrás.
  Con el día anterior ya solo se compara la capa 1, y si las sumas no cuadran, lo que el archivo no puede comprobar no entra.
- *Quedaba otra forma de guardar dos veces un día.* Si la primera noche salían el código viejo y el nuevo, entraban 12 días
  repetidos. El tope se vuelve a calcular cada noche.
- *«No se halló su rojo» era falso en San Regis.* La ANA publica uno, menor que su naranja. Ahora se dice, y por qué no se usa. En
  Corral Quemado y Picota también: está en otra unidad.

**Lo que enseñó:**

- **Leer al revés: de la frase publicada a la página.** Cuatro lecturas habían ido del dato a su fuente, y daban por buena la
  frase que se arma con él. Seis lectores que empezaron por la frase hallaron 17 cosas que cambian lo que se entiende.
- **«No dice quién» no quiere decir «no se sabe quién».** Antes de quitar un dato por no tener dueño, se busca al dueño.
- **Si el mismo tipo de falla vuelve, el arreglo está en el lugar equivocado.** Se había tapado una forma de romperse la
  fuente. Lo que faltaba era no depender de ella para saber quién es cada aparato.
- **Una prueba de roturas también necesita su control.** Si la copia sin cambios no pasa, «todas las roturas se ven» no dice
  nada. Se publicó una cuenta que no valía.
- **Un arreglo es código nuevo y se revisa como tal.** El hallazgo más grave de la segunda revisión lo creó la primera. Se
  prueba también qué deja en el archivo, y no solo que la corrida termine.
- **¿Cada frase de la nota está en su fuente, y el agua ya había salido?** Son dos preguntas que ninguna lectura había
  hecho.
- **Una alarma que se ignora por pasajera necesita memoria.** Si no se cuenta, lo pasajero puede durar meses.
- **Releer lo que se afirma, con otra pregunta.** Tres lecturas confirmaron que cada dato estaba en su fuente. La que más
  corrigió preguntó otra cosa: ¿es la misma estación, el mismo tramo, el mismo día? Cambió 57 de 80.
- **Un número oficial también caduca, y la prueba está en los avisos.** Se busca si la propia autoridad lo contradijo
  después: puso en rojo un caudal menor, o en naranja uno mayor. Así cayeron cinco.
- **La fuente directa puede existir.** El primer lector halló los rojos del río Piura en la prensa; el segundo, en la página
  del SENAMHI. Dos lectores que no se ven valen más que uno que relee.
- **Un programa que abre cada enlace** y busca el número, el lugar y el color encontró lo que tres lectores habían pasado
  por alto: páginas que no nombraban el lugar.
- **Buscar lo que falta, y no solo revisar lo que hay.** Nadie había preguntado qué desborde no estaba en la lista. Al
  hacerlo aparecieron 11, seis con menos agua que el rojo: justo los que cambian la respuesta.
- **Una métrica que mejora también puede ser una alarma.** Con todo en cero, el modelo «acierta» más.
- **Elegir a los «sanos» con el mismo método que se evalúa lo hacía ganar.** Los elige un criterio que no lo mira.
- **Una mutación que ninguna prueba ve a veces señala código que sobra.** Dos funciones quedaron más cortas.

**Queda pendiente:**

- Los cortes se rehacen con un año de archivo peruano (T300). Los casos y los rojos se revisan a mano al cierre de cada
  temporada (T302 y T306).
- Saber qué sitios son estaciones de río sin pluviómetro.
- Mostrarlo en el sitio: es de otra tarea, y ahí se abre G4.

## 2026-12-25 · Muertes por toda causa en el tablero

Encargo del propietario: agregar muertes al tablero, después de analizar qué cifras sirven y cómo se adaptan a lo que pide
quien lo usa: un número exacto, con corte de ayer, que se cargue solo y que se pueda comparar.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Cuatro fallas pasadas que toca (`AGENT.md`, sección 6): una fuente que cambia y publica un valor equivocado, un hueco leído como cero, un dato viejo que pasa por actual y una fuente que solo responde desde el Perú. Otras ramas tocan el tablero: se acordó qué escribe cada una | `test_ningun_cambio_pasa_callado`, `test_un_departamento_sin_un_mes_es_un_hueco_y_no_un_cero`, `test_si_deja_de_cuadrar_la_lectura_anterior_no_sigue_como_actual` |
| R1 | Meta: decir si se muere más gente que hace un año, en el país y por departamento, sin atribuir causa ni publicar nada de una persona. Puertas: G1, G1b, G2, G3a (la rama es pública), G4 (una frase en pantalla), G5 (la cuenta de los departamentos que suben), G6, G7 y G8 (cambia el programa del equipo del Perú; para volver atrás se revierte el commit, que publica el kit anterior, y se ejecuta `ACTUALIZAR`). Roles: ARC, QRE, DOM, DSV, SEC, PRL, ADV y UXA. El mapa del Tablero no cambia: es una frase en una fila que ya existe, y `tablero_mapa --check` lo da al día | Las de `test_tablero_externo_defunciones.py` y `test_sinadef.py`, que fallaban sin el lector y sin la cuenta |
| R2 | El registro es el SINADEF. Las cifras y sus límites, en [tablero/externo](tablero/externo.md#muertes-por-toda-causa) | Las respuestas de prueba son la cuenta del archivo oficial hecha desde el Perú el 25 de diciembre: 1 628 318 muertes. Antes salían de un sitio independiente que cuenta el mismo archivo; de 2024 a 2026 no cambió ningún número |
| R3 | Cinco rutas medidas y siete cifras posibles, abajo | `test_noviembre_contra_noviembre` |
| R4 | Las cinco formas de fallar están en la descripción del PR | `test_departamentos_que_suben_mas_que_en_cualquiera_de_sus_doce_meses` |
| R5 | `sinadef.py` (la cuenta, en el equipo del Perú), `ext_defunciones.py` (la lectura) y una frase en la fila de Salud (`modelo1.js`). La primera versión leía el sitio independiente; dos revisiones hallaron, entre otras cosas, que un archivo incompleto se publicaba a la segunda lectura. La tercera, ya con el archivo oficial, halló que la celda del departamento salía tal cual a la rama pública, que un ZIP dañado podía costar la copia de todas las fuentes de esa noche y que nadie se enteraba si el equipo dejaba de contar. Al releer esos arreglos hallaron que los límites nuevos rechazaban un diciembre como el que va: se habían probado solo con los meses con que se ajustaron. Y una última lectura, que simuló cuatro meses de noches, halló que si la descarga no cabía en la memoria se perdía la copia de todas las fuentes: la prueba llamaba a la cuenta y no a la recolección entera. Medido el archivo oficial, pesaba 690 MB, más que el tope de 500 que se había supuesto: esa versión lo habría rechazado todas las noches. Ahora se cuenta mientras baja y no se baja si no cambió. Dos revisores de esa versión hallaron que un retorno de carro suelto en una celda costaba la cuenta de todas las noches y que un error de la conexión podía repetir la línea de una persona en el índice público | `test_si_no_cabe_en_la_memoria_la_noche_se_guarda_igual`, `test_un_diciembre_como_va_se_acepta_en_enero_aunque_no_haya_una_lectura_anterior`, `test_ninguna_linea_sale_de_la_cuenta`, `test_la_memoria_no_crece_con_el_archivo`, `test_el_archivo_del_minsa_se_cuenta_mientras_baja`, `test_si_el_archivo_no_cambio_no_se_baja`, `test_un_salto_raro_en_la_celda_de_una_persona_no_detiene_la_cuenta`, `test_el_error_de_la_conexion_no_repite_una_linea_del_archivo`, `test_si_el_equipo_del_peru_no_cuenta_las_muertes_mas_de_un_dia_se_abre_una_incidencia` y `test_el_dengue_y_las_muertes_caben_juntos_en_la_fila_de_salud` |
| R6 | Mutaciones y suite completa, en el PR | Las del PR |
| R7 | Cambios de formato simulados con `tools.deriva_tablero`: cada uno avisa o no cambia nada | `test_deriva_tablero.py` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**Rutas.** Desde fuera del Perú, el portal de datos abiertos bloquea al robot (418) y los dos servidores de archivos del Minsa
también (403): no se rodean. La copia de Zenodo acaba en mayo de 2024. El sitio independiente respondía, pero no dice quién lo
opera. El propietario pidió medir el archivo oficial desde el equipo del Perú,
con el nombre propio del robot: respondió, y es el que se usa (T50).

**Cifras que se dejaron fuera.** Las muertes por lluvias, porque los certificados no las nombran; el cambio desde ayer, porque
los últimos días siempre están incompletos; el «exceso de muertes», porque depende del modelo; y las muertes por dengue de
los certificados, porque ya se muestran las del CDC.

**Queda pendiente:** medir cuánto cambia un mes después de cerrado, para confirmar o corregir los siete días y los límites de T53; y ejecutar
`ACTUALIZAR` en el equipo del Perú cuando esto se fusione. Y algo anterior a este cambio: las demás fuentes del tablero
no abren una incidencia si llevan más de un día caídas (`AGENT.md`, sección 5); hoy solo se vigila que llegue el documento.

## 2026-12-25 · Lluvia fuerte con 3 horas de aviso

Encargo del propietario: seguir las tormentas como se sigue un huracán, con radar del SENAMHI y de la UDEP, y avisar
con tiempo de actuar («al menos 3 horas»). El método, los aciertos y las nueve vueltas de prueba están en
[tormentas.md](tormentas.md); lo que se pierde, en [TRADEOFFS.md](TRADEOFFS.md) (T30 a T42).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se leyeron las fallas de `AGENT.md` sección 6 y lo que ya hacen `tablero.yml` y `tablero-prospectiva.yml`. Dos se podían repetir aquí: un horario que GitHub empieza horas tarde y un dato viejo mostrado como de ahora | `test_la_imagen_vieja_no_se_presenta_como_ahora` y las de vigilancia en `tablero-vigila.test.mjs` |
| R1 | Meta: de cada 10 lluvias fuertes que empiezan, cuántas se anuncian con 3 horas o más, y cuántas marcas sobran. Se fijó antes de elegir el modelo | `test_cuenta_a_mano_las_que_empiezan_y_las_que_se_anunciaron_a_tiempo` |
| R2 | Fuentes medidas: radar del SENAMHI (una imagen cada 5 minutos para Piura, Ica y Lima, con permiso si se lo cita; GitHub no la alcanza y no hay archivo para probar. Hasta el último día se creyó que solo había un informe por hora: se había mirado la página de avisos y no la de investigadores) y de la UDEP (sin permiso escrito), IMERG (pide cuenta, llega tarde), GOES-19 (abierto, cada 10 minutos), y el pronóstico satelital del SENAMHI (abierto; 11 días comparados, no suma). El ángulo del satélite se comprobó con el ejemplo resuelto de la guía de la NOAA | `test_el_angulo_del_satelite_cae_donde_dice_la_noaa` |
| R3 | Rutas comparadas con los mismos días: lo habitual, quieta, movida, regresión logística, solo modelos del tiempo, árboles, y la mezcla. La regla para adoptar la mezcla se escribió antes de ver el resultado, y no la pasó | `python -m tools.tormentas_ajuste comparar` |
| R4 | Siete decisiones con cinco objeciones cada una, en `tormentas.md` | `test_every_decision_red_team_in_docs_process_is_complete` no llega a ese archivo: se revisó a mano |
| R5 | Motor, contrato, API, página, tarjeta, flujos y vigilancia | `test_tormentas_*.py`, `tormentas-pagina.test.mjs`, `tablero_tormentas.test.mjs`, `tablero-vigila.test.mjs` |
| R6 | La primera corrida con datos reales mostró un hueco gris en el centro de la tormenta de Piura: la marca de calidad de la NOAA se leía mal y la mitad de los núcleos se perdía. Se bajaron otra vez los 111 días, se volvió a ajustar y a medir. Cinco revisiones por roles sobre todo el cambio y tres más solo sobre lo corregido. Lo más serio que hallaron las primeras: donde el satélite no veía se decía «0 %», las marcas falsas se contaban distinto que las anunciadas, y el trabajo que lee archivos de internet tenía permiso de escribir. Las segundas (25 hallazgos): a 100 km de un hueco del satélite la probabilidad seguía saliendo baja; la cuenta de aciertos se habría detenido sola a los cinco meses por un tope de tamaño; un día sin imágenes detenía la cuenta de los siguientes; y cinco pruebas de la corrección pasaban aunque se quitara lo que decían cuidar. Un tercer repaso, solo sobre esos arreglos, halló catorce defectos menores: cerca de la medianoche se aceptaba un pronóstico de las 24:30, que después detenía el servicio; si a un departamento le faltaba solo la última ventana, la página decía que no había dato de ninguna; una franja sin dato de 16 km no activaba la segunda cuenta; y una falla de un rato podía dejar un día sin comprobar para siempre | `test_cerca_de_un_hueco_no_se_da_un_numero_bajo_que_sale_de_no_haber_visto`; `test_un_dia_sin_satelite_no_detiene_la_cuenta_de_los_que_siguen`; `test_la_marca_de_calidad_es_de_bits_y_la_de_coeficientes_vecinos_no_borra_el_nucleo`; `RedDeMentira` y `ConHueco` en `test_tormentas_comprobacion.py`; `test_si_solo_falta_la_ultima_ventana_las_otras_se_leen` |
| R7 | Qué pasa si la NOAA cambia unidad, escala, satélite, borde o el sentido de los bits; si el ECMWF cambia unidad o grilla; si faltan los modelos del tiempo; si la computadora que calcula duerme, vuelve sin red, tiene el llavero cerrado o corre dos vueltas a la vez; si se instala a mitad de una vuelta | `DERIVAS` en `test_tormentas_fuentes.py`; `test_tormentas_equipo.py`; `tormentas.md`, «Si se detiene» |
| R7, otra vez | El reloj cambió de lugar antes de publicar. La primera versión corría en GitHub, con cada corrida pidiendo la siguiente, y guardaba los pronósticos en una rama. Los términos de GitHub no lo permiten y arriesgaba la cuenta que publica el sitio. El propietario eligió calcular en su Mac sabiendo que no hay pronóstico mientras duerme (T34, T37). Se retiraron esa cadena, su rama y sus pruebas. La instalación entera se prueba en una Mac de GitHub, con launchd y el llavero de verdad | Paso «Instalar, esperar la primera vuelta y quitar» de `tablero-tormentas.yml`; `test_con_el_llavero_de_verdad` |
| R7, tercera vez | Una revisión independiente del programa de la Mac, antes de instalarlo, con fallas provocadas a propósito: 11 hallazgos, 10 corregidos. Lo más serio: una línea dañada en la cuenta de los aciertos, o un modelo del tiempo guardado a medias, detenían el pronóstico; un reloj adelantado borraba lo guardado; dormida, macOS se saltaba la vuelta; y nada probaba a qué entrada del tablero se envía. El que queda: si la clave nunca se pega en Cloudflare no se abre ninguna incidencia, porque sin un primer envío no se sabe si alguien instaló el programa; se mira `--estado` una vez al instalar | `test_un_reloj_adelantado_no_borra_nada_ni_anota_dias_que_no_pasaron`, `test_una_linea_danada_en_la_cuenta_no_detiene_el_pronostico_y_ese_dia_se_cuenta_otra_vez`, `test_la_vuelta_programada_calcula_envia_a_su_entrada_con_su_clave_y_deja_el_estado` y otras 10; 19 mutaciones, todas detectadas |
| R8 | Informe en el PR, con un examen único en 26 días que no se usaron para nada. Salió por debajo de la validación (54 % contra 59 % en el país; 38 % contra 70 % en la costa, con solo 8 lluvias) y por la regla escrita antes la página muestra la cifra peor. Falta la revisión de una persona que haga pronóstico del tiempo y la consulta legal (T38) | Sin prueba: es un informe |

## 2026-12-25 · Dengue: la página y la línea del tablero

Continúa la entrada que sigue, que trae los datos. Aquí se ven: una subpestaña pública y una línea en «Lo que viene».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca (`AGENT.md`, sección 6): un dato viejo que parece de hoy, un vacío leído como «no hay», un mapa que sale todo negro y una vista que reescribe la dirección de otra (E26). Por eso la lista vencida lo dice primero, «sin dato» no es «ninguno», los colores salen de clases y la dirección solo se escribe si sigue siendo la propia | `test_tablero_publico_dengue.py`, `test_anotar_despues_de_irse_no_devuelve_a_la_persona` |
| R1 | Meta: que quien decide encuentre en menos de un minuto qué distritos mirar, por qué, y cuánto creerle a la lista. Puertas: G0, G0b, G1, G1b, G2, G3a (dos pedidos nuevos al mismo sitio, y el de los límites dice qué departamento se eligió; no se guarda nada), G3b, G4, G5, G6 y G7 | `test_al_abrir_salen_las_quince_primeras_y_el_boton_trae_las_demas_sin_perder_el_foco` |
| R1, G0b | Gap: ninguna persona que decida dónde intervenir la ha usado todavía. La prueba chica: pedirle a tres que digan los tres primeros distritos que visitarían y por qué | Sin prueba: falta esa conversación |
| R2 | Reglas que ya existen: [cómo agregar algo al tablero](tablero/subpestanas.md), WCAG 2.2 AA y las del sitio para el color. Para el pronóstico, el rango junto a cada número y las frecuencias («29 de cada 100») en vez de probabilidades | Sin prueba: es lectura |
| R3 | Rutas, abajo | `node --test python/tests/js/tablero-dengue.test.mjs` |
| R4 | Ocho formas de fallar, abajo | Abajo |
| R5 | La página, la línea, los límites por departamento y el mapa interactivo del tablero al día | Las del PR |
| R6 | A 1366 × 768 y a 390 píxeles, en claro y en oscuro, con teclado y con axe (WCAG 2.2 A y AA). Lo que no llega se corta a propósito: la lista, el mapa y los límites de un departamento. De 56 errores puestos a propósito en lo corregido, ocho pasaron sin que nada fallara; ahora cada uno tiene su prueba | `test_lo_que_no_llega_se_dice_con_su_nombre_y_lo_demas_sigue` |
| R7 | La página decía que la ventaja en «puede empezar» faltó solo en 2025, porque comparaba listas de 50 y no la que se publica; con la publicada, faltó en 2021 y 2025. Se agregó al documento de datos qué hizo cada año | `test_cada_anio_dice_que_hizo_la_lista_que_se_publica` |
| R7, revisión | Seis revisores en sesiones aparte vetaron dos puertas (G4 y G6). Otros cinco, sobre lo corregido, dieron por resueltos esos dos vetos y pusieron otros dos (G1 y G6). Otros cuatro, sobre eso, ninguno. Lo que encontraron y cómo quedó, abajo | Abajo |
| R7, Codex | La lista esperaba a los mapas: con un servidor que acepta el pedido y no contesta, no salía nunca. Ahora sale sola, dice «Cargando el mapa… La tabla está completa» y a los 20 segundos da el mapa por perdido, dice por qué y lo anuncia. Sirve también sin `AbortSignal.timeout`, y un archivo sin mapa es una falla que se dice | `test_la_lista_no_espera_a_un_mapa_que_no_contesta`, y en Node «un mapa que no llega dice por qué» |
| R8 | Informe en el PR. Sin verificar: una persona de verdad usándola, y un lector de pantalla | Sin prueba: es un informe |

**Rutas de R3**

| Pregunta | Respuesta |
|---|---|
| ¿Pintar los distritos o poner círculos? | Círculos. Son conteos, y pintados el tamaño del distrito se leería como cantidad de casos. Además, 28 de los 50 medirían menos de 3 × 3 píxeles a la escala del país, y 10 con el recuadro de Lima (T82) |
| ¿Un mapa o dos? | Dos: en uno solo, los 23 distritos de Lima y Callao de la lista se tapan |
| ¿La probabilidad del modelo o lo que pasó? | Lo que pasó con los marcados así (T83) |
| ¿Una fila en «Cómo amaneció», una línea en «Lo que viene» o solo la página? | La línea y la página (T81) |
| ¿Mostrar los 50 y los 105 de una vez? | Quince y un botón: en un teléfono, 105 filas apiladas son 23 pantallas |
| ¿El número del círculo junto al puntero o en un renglón fijo? | En un renglón, sobre el mapa. Junto al puntero tapaba a los vecinos y no se podía cerrar (WCAG 1.4.13) |
| ¿Por habitante con lo notificado o con lo esperado? | Con lo esperado, que es lo que dice el título de la lista, y con el número a la vista |
| ¿Cómo queda el departamento en la dirección? | El anfitrión la reemplaza sin rehacer la caja, y solo si sigue siendo la suya. Cambiar `location.hash` rehacía la página y perdía el orden y la fila marcada; `routeOwner` escribe filtros con `?`, y aquí las partes van con `/` (T92) |
| En el teléfono, ¿primero el mapa o los nombres? | Los nombres: con el mapa primero, el primer distrito quedaba a 2,2 pantallas |

### Decision red team

1. Alguien toma la lista por un aviso oficial. Fixed: lo primero que se lee bajo el título es que no lo es, y la línea dice «(modelo)».
2. La lista se queda vieja y nadie lo nota. Fixed: desde los 11 días del corte, o al pasar su periodo, lo primero que sale es que no sirve para decidir hoy (`test_una_lista_vieja_lo_dice_primero_y_un_aviso_del_programa_se_ve`).
3. Un distrito que no sale se lee como «sin dengue». Fixed: todos los que tienen 10 casos o más están en el mapa de las dos listas, al elegir un departamento salen por su nombre, y la página dice qué quiere decir no estar (`test_en_puede_empezar_los_distritos_con_mas_casos_salen_en_gris_con_su_nombre`).
4. La gente mira el número y no el rango. Fixed: el rango va en la misma celda. Gap: no se sabe si se lee hasta que alguien la use.
5. El color solo dice algo. Does not apply: hay un color para la lista y un gris para los demás, y el nombre, el tamaño y la tabla dicen lo mismo.
6. Repite o contradice al puntaje por departamento del otro equipo. Does not apply: la página dice qué ordena.
7. Las sedes de la organización salen del navegador. Does not apply: se cuentan ahí mismo y no se envían («con sedes cuenta las que están en cada lista», en `tablero-dengue.test.mjs`).
8. Señala barrios y daña a quien vive ahí. Trade-off T85.

### Lo que encontró la revisión

| Quién | Qué pasaba | Cómo quedó |
|---|---|---|
| DOM y DSV, veto en G4; ARC | En «Puede empezar» los 50 distritos con más casos salían en blanco, y la cuenta de los demás decía 288 en vez de 338 | Van en gris, con su nombre, en la cuenta y en la tabla de su departamento |
| QRE, veto en G6 | En enero, sin una semana en la fuente, la página decía «0 casos en las últimas cuatro semanas» | Dice que no hay un total y da lo estimado |
| QRE y ARC | Los archivos de límites no estaban en la tabla de roles, y la línea nueva se confundía con «Señales» en el mapa del tablero | Una fila y un selector |
| ARC, DOM y DSV, ADV y UXA | «Casos por habitante» ordenaba por lo notificado, sin mostrar el número | Ordena por lo esperado, lo muestra y dice que solo compara a los de la lista |
| ADV y UXA | La línea del tablero no decía nada cuando la lista traía una advertencia | Dice «ver aviso» y no nombra a ningún distrito |
| DOM y DSV | «Brote» sin decir que es la medida de esta página; las cuatro semanas, sin fechas; dos cifras sin su intervalo o su número de casos | La definición con la del MINSA al lado, las fechas, el intervalo y el número |
| DOM y DSV | Lo comprobado sumaba listas que comparten semanas y comparaba con mapas que ven menos, sin decirlo | Se dicen las dos cosas, con los puntos que hay que restar |
| ADV y UXA | Contraste de 4,1 a 1 en la fila marcada, un cuadro flotante que no se cerraba, un título fuera de la pantalla a 320 píxeles, cambios que no se anunciaban y el foco perdido al cambiar de lista | Corregidos, con axe sobre la fila marcada y una prueba para cada uno |
| ADV y UXA, SEC y PRL | No decía quién hace el pronóstico, y «¿Cuánto acierta?» no traía fuentes, fecha ni advertencias | Las tres partes dicen quién, con qué y de cuándo |
| ARC | El departamento elegido no quedaba en la dirección, y T82 se justificaba con una cuenta sin el recuadro de Lima | Queda, sin rehacer la página; la cuenta trae las dos medidas |
| ARC, veto en G1; SEC y PRL | Lo corregido traía de vuelta E26: al elegir un departamento justo después de tocar otro enlace, la página devolvía a la persona | El anfitrión escribe solo si la dirección sigue siendo la suya |
| QRE, veto en G6 | Una prueba pasaba el techo de complejidad y otra no podía fallar por lo que decía probar | Partida en dos; la otra corre con la consulta de cada minuto |
| DOM y DSV, SEC y PRL | La definición de brote citada era de una norma derogada en julio de 2025 | La de la NTS 230, vigente |
| DOM y DSV | «Cada brote se cuenta unas cuatro veces» | Son 2,5 en promedio, contadas de 2021 a 2026 |
| QRE | Sin el mapa, un departamento sin filas salía sin nombre | Los nombres ya no dependen del mapa |
| ADV y UXA | Que la lista venció o que faltan los límites no se anunciaba, y el foco saltaba al menú sin haber cambiado de parte | Corregidos, con su prueba |
| QRE, ADV y UXA | Una dirección como `/constructor` rompía la página, una respuesta tardía deshacía la última elección, y una pestaña abierta varios días no avisaba que la lista venció | Corregidos, con su prueba |

## 2026-12-25 · Consolas: «Salir» que no salió, y «menos de 5» que no era

Hallazgos C1, C2 y el de «Salir» de la primera vuelta de personas simuladas, en el PR 273.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Una acción que no pasó no puede decir que pasó (`AGENT.md`, sección 6): «Salió» se decía aunque el pedido fallara, y un total desconocido se guardaba como «menos de 5» | Las de abajo fallan con el código anterior |
| R1 | Meta: «Sesión cerrada» solo si el servidor lo confirma, y cada total de salud dice si es pequeño o si no se sabe. Puertas: G1, G2, G3a, G3b, G4 y G6 | Las mismas |
| R3 | Dos decisiones, abajo | Abajo |
| R4 | Las objeciones, abajo | Abajo |
| R5 | `public/admin/salida.js` para las cuatro consolas; `suprimidos` en el contrato interno y `conSuprimidos` al leer lo viejo | `test_tablero_carga.py`, `tablero_documento.test.mjs`, `salida-consolas.test.mjs` |
| R7, revisión | Cinco revisores en sesiones aparte. Quien entraba en `/tablero/` después de una salida fallida perdía su sesión al abrir la consola; el aviso no se anunciaba en un lector de pantalla; la respuesta tardía movía el foco mientras alguien escribía su contraseña; y Documentos decía que nada quedaba en el equipo, aunque deja bajar un PDF. Corregido. «Salir» de las pantallas todavía calla un fallo: está en `claude/tablero-vuelta-2` | `salida-consolas.test.mjs`, `test_entrar_en_las_pantallas_tambien_reemplaza_la_salida_pendiente` |
| R7, lugares | «Dejar solo estas N» no contaba como cambio, y un lugar agregado por error y quitado con «×» volvía al guardar, porque las listas seguían elegidas. Corregidos. Pedir «Agregar» otra vez sí lo agrega | `geo_recorridos.test.mjs`; falla sin el arreglo, y las tres mutaciones mueren |
| R7, Codex | Una corrección abierta que sobrevivía a una sesión vencida tomaba la revisión nueva de la lista y pisaba sin aviso la que otra persona había guardado en el medio. El formulario conserva la revisión con la que se abrió. La consola del Tablero ya lo hacía | `geo_recorridos.test.mjs`, «mientras la sesión estaba vencida» |
| R7, rótulos | La API obligaba a los robots a marcar como ejemplo los datos reales de las instituciones, y la sala escondía el rótulo de cada panel. Ahora `demo` es de cada documento, y cada pantalla, ventana y hoja impresa nombra la parte inventada (T142, T143) | `test_tablero_pantallas.py` en escritorio, celular y sala; `tablero_ingesta.test.mjs`; `tablero-contraste.test.mjs` |
| R7, el PR 323 | Otra sesión corrigió lo mismo a la vez. Se trajo lo que hacía mejor: lo inventado no ordena, no cuenta y no entra en lo de afuera. No se trajo cambiar la API y los robots juntos: hasta publicar, cada envío daría 409 | `tablero-pantallas.test.mjs`, «Lo de afuera de verdad con lo interno de ejemplo» |

### Decision red team

**Una marca de salida pendiente en el navegador.** Alternativas: esperar al servidor antes de tapar los datos (quedan a la vista
si no contesta) o taparlos y decir «Salió» sin mirar la respuesta (lo que había).

1. La marca cierra la sesión de otra persona. Fixed: entrar la quita, en la consola y en las pantallas, y el pedido lleva la cuenta que salía.
2. La marca dice quién usó el equipo. Does not apply: no lleva cuenta ni datos.
3. El navegador no deja guardar. Fixed: la salida funciona igual, sin el recuerdo al recargar.
4. El servidor no contesta nunca. Fixed: a los 8 segundos se da por fallida y se dice.
5. Nadie recarga la página. Trade-off T97.

**`suprimidos`, la lista de los totales de 1 a 4.** Alternativas: un número centinela como -1 (un lector que no lo conozca lo
suma) o un campo por total (cinco campos más en cada registro).

1. Un registro viejo no la trae. Trade-off T96.
2. Un lector viejo del documento falla. Does not apply: el único lector es el tablero, que se publica con el mismo cambio.
3. La lista revela un total. Does not apply: dice «de 1 a 4», lo mismo que ya decía la pantalla.
4. La lista y los vacíos se contradicen. Fixed: el servidor la arma, no la toma de quien carga; el contrato la comprueba.
5. Un documento guardado antes ya no pasa el contrato. Trade-off T96: se dice en `docs/tablero/interno.md`.

## 2026-12-25 · Tablero: un dato que deja de llegar no puede parecer una mejora

Hallazgos T3, T4, T5 y C3 de la primera vuelta de personas simuladas.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Una causa detrás de los cuatro: lo vencido se descarta antes de resumir y el resumen no dice que falta. Con el aviso de lluvia atrasado el titular bajaba de rojo a naranja, tres agencias pasaban a «Sin peligro», y con los reportes vencidos salía «0 islas · Ayer: 2 islas». C3 es el caso inverso: un hueco relleno con la cifra de todo el país | Las pruebas de abajo fallan con el código anterior |
| R1 | Meta: ninguna falta de dato baja un nivel, pone un cero ni toma una cifra de otro lugar | La misma |
| R2 | La regla ya estaba escrita en `modelo1.js` («un «sin peligro» con otra fuente de avisos caída no se puede afirmar») y no se aplicaba en el titular ni en las sedes | Lectura del código |
| R3 | Tres rutas, abajo | Abajo |
| R4 | Cinco objeciones, abajo | Abajo |
| R5 | `ultimoNivel`, `callado` y `sinReporte` en `modelo1.js`; `enSuZona` en `modelo3.js`; `capacidad` en `modelo2.js`; `plegado` en `pantalla1.js` | `tablero-pantallas.test.mjs` |
| R6 | 19 mutaciones; cuatro sobrevivieron, cada una recibió su prueba y ahora mueren todas. Titular más largo medido a 1366 × 768 y 1920 × 1080, también con letra ancha | `test_lo_que_deja_de_llegar_no_parece_mejora_y_cabe_en_una_vista` |
| R7, revisión | Cinco revisores en sesiones aparte (QRE, DOM y DSV, ADV y UXA, SEC y PRL, ARC). QRE vetó G6: un huaico escrito a mano salía con «42 distritos», la cuenta de todo el país. Además, el nivel que callaba llevaba la hora y la cifra de otra fuente, un aviso terminado o un hecho a mano vencido salían como fuente muda, no había plazo, y una sede en amarillo perdía su color. Corregido, con una prueba para cada uno | `tablero-pantallas.test.mjs`, de «un hecho a mano muestra su propia cifra…» a «un hecho a mano que venció…» |
| R7, 2.ª vuelta | Se levantó el veto. Pidieron: que un nivel de hace semanas no tape al que calló hoy, que la hora sea la de la estación muda y no la del resumen, y que en las agencias un aviso vencido no salga como «sin leer». Y encontraron una falla anterior: el 24 de diciembre la capa de quebradas por distrito seguía en el aviso del 18, lo expuesto ya era de uno del 24 con zonas en rojo, y la fila decía «ya venció». Ahora dice que rige uno más nuevo cuyo nivel no llegó. Gap: con un rojo de lluvia confirmado, eso está en su fila y no en el titular | `test_el_aviso_de_quebradas_de_hace_seis_dias_no_dice_como_esta_hoy`, «lo que calló hace mucho no tapa…», «la hora de una estación muda es la suya…» |
| R7 | Infraestructura, salud y equipo con solo una parte vencida siguen sumando lo viejo; lo dice la etiqueta «N vencidos» (T95). Un daño o un enfermo no desaparece porque pasen 24 horas, una vía cortada sí puede | Sin prueba nueva |

## 2026-12-25 · Tablero: un aviso de quebradas más nuevo no se da por vencido

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El 24 de diciembre la capa por distrito del SENAMHI seguía en el aviso del 18, y las de lo expuesto ya eran de uno del 24 con zonas en rojo. La fila decía «El último aviso de quebradas publicado ya venció». Es el mismo caso que la capa vacía, que ya se comprobaba contra sus hermanas (`_vacia_de_verdad`) | `test_el_aviso_de_quebradas_de_hace_seis_dias_no_dice_como_esta_hoy` falla con el código anterior |
| R1 | Meta: «ya venció» solo si se miró y no hay otro. Puertas: G1b, G4 y G6 | La misma |
| R3 | Rutas: tomar el nivel de las capas de lo expuesto (no dicen el del distrito, solo el de cada vía o centro poblado) o decir que falta. Se eligió la segunda | Lectura de las capas |
| R4 | Que la fuente quede en error y abra una incidencia: es lo que pasa, y es cierto. Que las hermanas tampoco respondan: se dice que no se pudo comprobar | `test_si_no_se_pudo_mirar_lo_expuesto_no_se_dice_que_el_aviso_vencio` |
| R7 | Una sede cuyo distrito no estaba en el aviso viejo tampoco sale «Sin peligro»: el hueco es de todas (PR 260) | «sin ningún aviso de quebradas leído, ninguna sede sale «Sin peligro»…» |

## 2026-12-25 · Los avisos que salen después de la copia nocturna se buscan en los mapas del SENAMHI

Parte de lo pedido con los avisos que faltaban: la lista se copia una vez por noche, y lo que sale después no se veía.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con la lista real cortada en el aviso 534 y los mapas del 535, el sitio no lo muestra | `test_a_red_warning_issued_after_last_nights_list_is_on_the_site` falla sin el cambio |
| R1 | Meta: un aviso con mapas se ve en la corrida siguiente, con su nivel, sus zonas y sus días. Puertas: G1, G2, G4 y G7. Roles: DOM, QRE, SEC y ADV | La misma |
| R2 | Los mapas traen el número, el nivel, los días y la emisión, y no el título (capturas reales del 522 y del 528) | `python/tests/fixtures/idesep` |
| R3 | Una decisión, abajo | Abajo |
| R4 | Las objeciones, abajo | Abajo |
| R5 | `enso/avisos_mapas.py`, `senamhi_idesep.apply` y `observatory._new_on_maps` | `tests/test_avisos_mapas.py` |
| R6 | Fallas puestas a propósito: de las 26 primeras, 9 no se notaron al principio y tienen prueba, o la línea sobraba. Una revisión independiente detuvo la primera versión con nueve hallazgos: ocho corregidos, abajo, y uno en T72 (un mensaje de Telegram que calza con dos avisos sale al lado de ellos). La segunda aprobó con siete cambios, también abajo | En el PR |
| R7 | Con el GeoServer caído quedan los que ya se habían publicado y siguen vigentes; con la lista ilegible se miran también los números anteriores al último citado | `test_if_the_server_fails_the_ones_of_the_last_publication_stay`, `test_without_the_list_it_looks_around_the_last_number_someone_cited` |
| R8 | Informe en el PR | Sin prueba: es un informe |

### Decision red team

**Una entrada propia, sin el título, hasta que llegue la lista.** Alternativas: esperar a la lista (el aviso rojo no se ve en todo
el día) o solo anotar una incidencia (la ve quien mantiene el sitio, no quien está en la zona).

1. El aviso sale dos veces cuando un mensaje también lo trae. Fixed: vale el mensaje, que trae el título, `test_a_warning_that_a_message_already_brings_is_not_repeated`.
2. El aviso cambia de nombre al llegar la lista y el Boletín lo anuncia otra vez. Fixed: es el mismo año y número, y la entrada es la de la lista, `test_when_the_list_brings_it_the_warning_of_the_list_is_the_only_one`.
3. Un aviso cancelado vuelve por sus mapas. Fixed si la lista dice que se canceló, `test_a_canceled_warning_of_a_partial_list_does_not_come_back_from_its_maps`. Gap: uno que se cancela antes de estar en una lista; está en T87.
4. Un viento o una llovizna se anuncian como lluvias. Fixed: el peligro sale del código del fenómeno, `test_only_rain_is_announced_as_rain`; y la llovizna de la lista, que ya se anunciaba así, `test_a_listed_drizzle_is_not_rain_either`.
5. Un mapa o un dibujo ilegible quita el aviso o sus zonas. Fixed: `test_a_map_or_a_drawing_that_cannot_be_read_does_not_take_the_warning_or_its_places_away`.
6. Una fecha imposible deja sin zonas a los demás. Fixed: `test_an_odd_answer_never_touches_the_other_warnings`.
7. Un boletín sin fechas tapa el aviso rojo, o un aviso conservado sigue amarillo cuando sus mapas ya son rojos. Fixed: `test_a_bulletin_without_dates_goes_inside_the_warning_of_the_maps`, `test_without_the_list_a_kept_warning_is_read_again`.
8. En enero, un número de diciembre esconde los primeros. Fixed: `test_in_january_a_warning_of_december_does_not_hide_the_first_ones_nor_ask_for_more`.
9. La búsqueda de los nuevos deja sin zonas a los de la lista, o pierde los que ya se habían publicado. Fixed: `test_the_listed_warnings_are_read_before_looking_for_new_ones`, `test_every_kept_warning_stays_however_many_fail`.
10. Un aviso que subió a rojo sale amarillo porque faltó un dibujo, o rojo sin decir dónde. Fixed: `test_a_warning_that_rose_to_red_is_red_even_if_a_drawing_fails`, `test_without_a_drawing_the_departments_of_the_bulletin_say_where`.
11. Un boletín con otros días lo tapa, o se pierden sus mensajes. Fixed: `test_a_bulletin_with_other_days_does_not_hide_the_warning`, `test_the_messages_of_a_kept_warning_are_not_lost`.
12. Demasiadas peticiones. Fixed: `test_with_a_list_up_to_date_it_only_asks_for_the_next_three_numbers` y `test_it_never_asks_without_end`.

## 2026-12-25 · La lista del SENAMHI manda sobre los mensajes que repiten un aviso

Encargo del coordinador, urgente: en la entrada siguiente, un aviso que alguien repetía se publicaba con los datos del mensaje.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con un mensaje que lo cita, el aviso de la lista cedía su lugar al mensaje: su título, su peligro y sus lugares eran los del texto | `test_a_message_never_changes_what_senamhis_list_says` falla con el código anterior |
| R1 | Meta: lo que el SENAMHI pone en su lista sale con sus datos, una vez, digan lo que digan los mensajes. Puertas: G1, G1b, G2, G4, G5 y G7. Roles: SEC y PRL, ARC y QRE, DOM y ADV | La misma |
| R2 | El histórico publicado (29 288 entradas): 141 mensajes citan un aviso de las dos listas guardadas. En 140 cabe todo lo que dicen (el peligro, las regiones y los días); el otro habla de la selva y enlaza un aviso de la costa y la sierra. A esas listas les faltan los avisos 500 a 529: otros 51 mensajes no se pudieron comparar. Y las alertas de 7 días de esa noche, antes y después del cambio: los mismos 9 avisos y el mismo nivel en los 25 departamentos del boletín | En el PR |
| R3 | Una decisión, abajo | Abajo |
| R4 | Las objeciones, abajo | Abajo |
| R5 | `sourcefeed.direct_avisos` y `fold_copies`, `senamhi_avisos.repeats`, `boletin.precedence` y `mergeCopies` | `tests/test_avisos_directos.py`, `zona.test.mjs`, `alertmap.test.mjs` |
| R6 | Mutaciones y el sitio en el navegador con los datos de esa noche | En el PR |
| R7 | Sin la lista, el aviso conservado de la publicación anterior reconoce los mensajes que ya tenía y los boletines nuevos del COEN que lo nombran. Una entrada rota de esa publicación no para la corrida, y un mensaje roto no quita el aviso que lo lleva dentro | `test_without_the_list_a_carried_warning_still_recognises_the_messages_that_repeat_it`, `test_without_the_list_a_new_bulletin_that_names_a_carried_warning_goes_inside_it`, `test_a_broken_entry_of_the_previous_publication_never_stops_the_run` |
| R8 | Informe en el PR | Sin prueba: es un informe |

### Decision red team

**Decir lo último que se supo, sin color.** Alternativas: seguir pintando el rojo vencido (afirma algo que nadie confirmó) o
solo escribir «sin dato» (deja sin saber que estaba en rojo).

1. El aviso terminó de verdad y se asusta de más. Fixed: si el robot dice que venció, la fila lo dice y no va en el titular; si no se sabe, va con su hora y hasta tres días (T93).
2. El titular queda largo. Fixed: caben dos líneas en el peor caso medido.
3. Con otro rojo confirmado, el que calla estorba. Trade-off T93: igual va primero, porque son lugares distintos; si estaba más bajo, solo se nombra, y con un rojo confirmado ni eso.
4. Falta un dato y se cuenta como agencia cerrada. Fixed: «Lo que viene» ordena por lo que se sabe perdido, «zonas: una agencia sin dato no cuenta como capacidad perdida».
5. El total del país ya no acompaña a Transporte ni a Agua. Trade-off T94: sigue en la ventana de detalle; en la fila se leía como del departamento.

**La entrada de la lista se publica siempre, y lo que la repite va dentro.** Alternativas: que ceda solo ante un mensaje del mismo
peligro (sus fechas, su lugar y su título seguirían siendo los del mensaje) o publicar las dos entradas (cada aviso saldría dos y
tres veces en la lista, y cada parte del sitio tendría que elegir cuál vale).

1. Un mensaje enlaza un aviso que no es el suyo, y dentro de otro no se lee. Fixed: solo va dentro si todo lo que dice cabe en el aviso; con otro peligro, otra región o un día de más sale aparte y sin su nivel, `test_a_message_never_changes_what_senamhis_list_says`, `test_an_entry_that_stayed_outside_a_listed_warning_does_not_take_its_level`. Gap: si no dice peligro, lugar ni días, vale su número o su enlace.
2. El SENAMHI alarga el aviso por Telegram después de la copia. Fixed: ese mensaje sale aparte, con sus días, `test_a_message_that_says_more_than_the_list_is_its_own_entry`. La primera versión movía el fin del aviso con lo que dijera el mensaje, y con un enlace equivocado se lo movía a otro. El SENAMHI alarga con un número nuevo: en tres de los nueve avisos de esa noche, y en ninguno de los 141 mensajes.
3. Un mensaje se reconoce solo por el mapa del aviso y queda fuera. Fixed: el mapa, Mi zona y el boletín toman los datos de la lista, `test_the_bulletin_takes_the_hazard_and_the_dates_from_senamhis_list_whatever_comes_first`, `los datos de un aviso son los de la lista del SENAMHI…`.
4. Se pierde el texto del mensaje. Trade-off T86.
5. El boletín cree que todo cambió y manda correos. Does not apply: la clave de cada aviso es su año y su número, y con la edición anterior armada con el código de antes no hay ningún cambio que anunciar.
6. Los avisos de otras instituciones no tienen una lista así. Does not apply: su propia publicación es la fuente.

**Lo que encontraron los revisores:** una función sobre el techo de complejidad, que la primera medición no vio; los puntos 1 y 2;
con las fechas de la lista al revés, el aviso tomaba las de un mensaje y podía salir terminado,
`test_a_warning_with_impossible_dates_stays_whatever_a_message_says`; y los lugares de un aviso con sus zonas leídas eran los del
boletín del COEN y no los de los mapas, `test_with_maps_the_places_of_a_listed_warning_are_its_zones_not_the_ones_of_the_bulletin`.

**Al unirlo con el nivel por lugar y día** (la entrada «El nivel es del lugar y del día», que se publicó antes): la entrada única conserva
sus zonas, y un mensaje que quedó fuera y repite el aviso sin mapas no cambia el nivel de ningún lugar a ninguna hora, venga antes o
después en la lista, `test_a_message_that_repeats_a_warning_changes_no_level_of_any_place_at_any_hour`.

**Lo que halló la revisión de esa unión** (dos sesiones, las dos aprobaron con cambios; 3 000 casos al azar en Python y 5 000 en el
mapa, y ninguno escondió, bajó ni acortó un aviso de la lista). Casi todo era lo contrario: algo que el mensaje dice de más y que
dejaba de leerse.

| Falla | Qué pasaba | Prueba que falla sin el arreglo |
|---|---|---|
| Un día de más, escrito de otra forma | «hasta el 31 de diciembre» o «el miércoles 30» se metían en un aviso que termina el 28 | `test_a_message_never_changes_what_senamhis_list_says` |
| Otros departamentos | «precipitaciones en Loreto y Ucayali» iba dentro de un aviso de la costa: solo se miraban las regiones | La misma |
| Un color más alto que la lista | «aviso rojo» desaparecía dentro de uno que la copia de la lista aún da amarillo | `test_a_message_with_a_higher_colour_than_the_list_is_its_own_entry` |
| Un friaje con lluvias | «Vigésimo friaje en la selva» no dice lluvias y salía del Boletín, aunque su mensaje las diga | `test_a_cold_spell_whose_message_names_the_rain_is_in_the_bulletin` |
| El PDF de otro aviso | Sin mapas, un boletín del COEN con Loreto movía allí el rojo de la costa (ya pasaba antes) | `test_a_bulletin_of_other_departments_does_not_move_a_listed_warning` |
| Un falso «Nuevo aviso» | En una corrida sin la lista, un mensaje nuevo del mismo aviso quedaba aparte | `test_without_the_list_a_new_message_that_links_a_carried_warning_goes_inside_it` |
| El nivel de otro aviso, al terminar | Un boletín con el número equivocado tomaba el nivel de esos mapas cuando el aviso terminaba | `test_a_bulletin_that_was_not_the_warning_does_not_become_it_when_the_warning_ends` |
| «Mi zona» sin fechas | El título de la lista no trae los días, y la única fecha era la de emisión | `zona.test.mjs`: «la línea de un aviso dice hasta cuándo…» |

Con las reglas nuevas, de los 172 mensajes y boletines reales del archivo (21 de octubre al 25 de diciembre) que citan un aviso de las
listas guardadas caben los mismos 170 que antes; los otros dos hablan de otro lugar o de otros días. Gap: un mensaje «en este
momento» que cita un aviso se suma a ese aviso en el Boletín y no en el mapa (ya era así); prueba propuesta, el mismo mensaje en
Piura con el 537 por empezar: el Boletín y el mapa dicen lo mismo.

**Lo que halló la revisión de esos arreglos** (los detuvo, con razón: tres traían su propia falla): «Aviso meteorológico N° 535 del
SENAMHI», a secas, volvía lluvia un aviso de calor en el Boletín, `test_a_bare_bulletin_does_not_turn_a_heat_or_wind_warning_into_rain`;
un solo departamento fuera de las regiones, que son aproximadas, descartaba el PDF entero del COEN,
`test_the_departments_of_a_real_bulletin_are_kept_whole_even_beyond_the_regions` (con los PDF reales 432, 435 y 439); y un aviso
alargado perdía su nivel cuando la lista de anoche lo daba por terminado,
`test_a_bulletin_with_more_days_than_the_list_is_the_same_warning_when_the_list_ends`. También se leen ahora «31/12», «30 dic»,
«hasta el 31» y «pasa de naranja a rojo» en el titular. La tercera revisión detuvo una parte más: comparar el texto entero dejaba
fuera al boletín del mismo aviso (por los departamentos de su PDF, su fecha de emisión o «Cruz Roja») y el Boletín lo anunciaba como
nuevo; se quitó, `test_the_rest_of_the_message_does_not_take_a_repeat_out_of_its_warning`. Gap: lo que un mensaje dice de más
fuera de su titular se lee en su enlace; prueba propuesta, un mensaje real así con lo que debía decir el sitio. La cuarta
aprobó con cambios: un aviso de la «selva sur» se tragaba el mensaje de la «selva norte, centro y sur»,
`test_a_message_that_names_more_parts_of_a_region_is_not_a_repeat`; y «baja de alerta roja a alerta naranja» se leía rojo,
`test_a_message_that_changes_the_color_counts_the_new_one`.

## 2026-12-25 · La franja corta escondía que la DHN todavía evalúa un tsunami

Lo halló la revisión automática del PR 276, ya fusionado, y se reprodujo con el boletín real de Kamchatka: con cinco peligros en
rojo en los 25 departamentos y uno más por venir, la forma más corta de la franja de la portada decía de qué eran los rojos y
dejaba la evaluación de la DHN dentro del detalle cerrado.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El código decía que lo de la DHN no se acorta nunca, pero la última forma (`conAlerta`) se escribió para una noche con alerta y no llevaba ninguna duda. La prueba al azar solo usaba boletines que ya tenían alerta | |
| R1 | Meta: lo que falta por saber (la DHN evalúa, su boletín no se leyó, faltan fuentes) se ve siempre sin abrir nada | «con muchos rojos, lo que la DHN no ha dicho…» |
| R3 | Ceden primero los rojos que vienen y después de qué peligros son los de ahora. La duda no cede | La misma y la prueba al azar, que ahora también usa boletines que evalúan |
| R4 | Sigue entrando en un teléfono | `test_la_franja_cabe_en_un_telefono[evaluacion-de-tsunami-y-mas]` |

## 2026-12-25 · Versiones fijas, permisos justos y avisos que se callaban en GitHub Actions

Encargo del propietario: cerrar las debilidades abiertas del inventario de T5. Esta entrada cubre los flujos de GitHub Actions; el kit del
recolector va aparte. Puertas: G0, G1, G2, G3a, G3b, G6, G7 y G9.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | 115 usos de acciones por etiqueta («v7»), 3 instalaciones sin versión, 7 flujos con permiso de escribir para todo el flujo, y las direcciones de las alertas en una variable y no en un secreto | Una lectura de los 17 flujos |
| R1 | Metas: cada acción es siempre el mismo código hasta que alguien la suba (las bibliotecas de `requirements*.txt` siguen con rangos); escribe solo quien lo necesita; las direcciones de las alertas van como secreto; un flujo programado que falla o deja de correr se ve | Escritas en `test_ci_gate.py`, `test_alert_email.py` y `watchdog.test.mjs` |
| R2 | No aplica: no cambia ningún dato ni texto del sitio | Sin prueba |
| R3 | Fijar por commit con la versión al lado (Dependabot sube las dos), contra dejar la etiqueta o copiar las acciones al repositorio, que habría que mantener | `test_every_action_is_pinned_to_a_commit` |
| R4 | Cinco dudas, abajo | Las de cada fila |
| R5 | Los flujos, `watchdog.cjs` y `alert_email.py` | Las mismas |
| R6 | Las pruebas nuevas fallan con los flujos anteriores. El commit fijado es el que la etiqueta ya usaba ese día | `git ls-remote --tags` de cada acción |
| R7 | Qué pasa si el secreto todavía no existe: se lee la variable, como antes | Las condiciones `ALERTS_ON` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**Cinco dudas:**

1. ¿Y si una versión fijada tiene una falla conocida? Fixed: Dependabot propone la nueva cada mes, y el PR corre toda la CI.
2. ¿Y si una dirección sale suelta en un registro? Fixed, una vez que estén en el secreto: cada una se tapa aparte, y el error de un envío dice solo su tipo y su
   código (`test_the_log_never_shows_an_address`).
3. ¿Y si un flujo programado nunca corrió, o se rompió antes de contar lo que halló? Fixed: también abre el issue (`watchdog.test.mjs`).
4. ¿Y si el vigilante deja de correr? Does not apply: ya lo reactiva el flujo diario, y eso no cambió.
5. ¿Y si los cuatro flujos de muestras no pueden subir su rama? El permiso pasa del `checkout` al paso que sube; se comprueba al
   lanzarlos a mano. Sin verificar todavía.

**Queda pendiente:** que quien administra pase las direcciones de la variable `ALERT_EMAILS` a un secreto con el mismo nombre y borre
la variable.

## 2026-12-25 · Darse de baja borra, y si no borró nada lo dice

La revisión del sitio con personas simuladas halló, en una copia local, que la página podía decir que el correo se borró sin que se
borrara. El arreglo se separó de un cambio más grande que sigue en revisión, para que salga antes. Se probó con direcciones
inventadas, nunca con las de quienes están suscritos.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se reprodujo antes de tocar nada. La prueba del navegador usaba un servidor inventado que siempre respondía «bien», la del recorrido salía por el otro enlace y una prueba de la función exigía esa respuesta | Las dos de abajo, que fallan con el código anterior |
| R1 | Meta: lo que dice la página es lo que quedó en la lista que lee n8n. Roles: QRE, SEC, ADV, PRL y UXA | `test_erasing_from_preferences_erases_and_an_old_link_says_it_did_not` |
| R3 | Tres rutas. Detalle abajo | «una baja que no borró nada lo dice, sin revelar si esa suscripción existe» |
| R4 | Cinco dudas, abajo | Las de cada una |
| R5 | `unsubscribe()` en `boletin-subs.js` y `wireErase()` en `boletin.js` | Las mismas |
| R6 | Con la función anterior fallan las dos pruebas nuevas de `boletin-subs.test.mjs`; con la página anterior, las dos nuevas del recorrido | `boletin-subs.test.mjs` |
| R7 | Si la base no responde, la función falla y la página dice que no se pudo; nunca que se borró | Sin prueba nueva: es el camino de error que ya tenía |
| R8 | Informe en el PR. Queda aparte el aviso de privacidad del formulario | Sin prueba: es un informe |

**Decision red team: qué responde una baja**

Alternativas: mandar a la página la clave de baja junto con las preferencias, que reparte una clave más; buscar por correo a quién
fue de un enlace viejo, que obliga a firmar toda la lista en cada pedido; aceptar la clave de preferencias de la misma fila y decir
la verdad cuando no hay nada que borrar (elegida).

1. ¿Y si la respuesta revela quién está suscrito? Fixed: una clave dañada, una de otro uso y la de una fila que ya no está reciben
   la misma frase (`boletin-subs.test.mjs`).
2. ¿Y si alguien recibe el enlace de preferencias y borra a otro? Solo vale desde la página, no con el botón del programa de
   correo. Lo que queda es Trade-off T100.
3. ¿Y si se borró, la respuesta se perdió y la persona lo intenta otra vez? Fixed: la primera frase decía «no se borró nada», y era
   lo contrario de lo que pasó. La de ahora es cierta también ahí (`boletin-subs.test.mjs`).
4. ¿Y si se toca dos veces, o se guarda y se borra a la vez? Fixed: los botones esperan la respuesta
   (`test_saving_and_erasing_wait_for_each_other_and_a_failure_is_not_a_done`).
5. ¿Y si la página vuelve a decir algo que no pasó? Fixed: la prueba compara lo que dice con la lista que lee n8n, y una respuesta 200
   que no es la de la API ya no cuenta como hecha.

**Queda pendiente:** quien usó «Borrar mis datos» antes de este arreglo puede seguir en la lista. No se guarda quién lo pulsó, así que
decide el propietario si se avisa en el boletín siguiente.

**Lo que enseñó:** para no revelar un dato basta decir la misma frase cierta en todos los casos. Una prueba de una promesa lee lo que
quedó guardado, no el mensaje.

## 2026-12-25 · Qué dice el formulario de sus datos y qué puede mandar el flujo de confirmación

Encargo del propietario: cerrar las debilidades abiertas del inventario de T5. Esta entrada cubre la suscripción al boletín;
la baja y las consolas tienen la suya. Puertas: G0, G1, G1b, G2, G3a, G3b, G4, G6, G7, G8 (el flujo de n8n se importa a mano) y G9.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se comprobó cada punto en el código antes de tocarlo. Uno ya estaba arreglado (el correo de prueba cuenta en el tope del día) | La que ya existía en `boletin-subs.test.mjs` |
| R1 | Metas: el formulario dice por dónde pasa la dirección; el flujo de confirmación no manda más texto que el suyo; unas pocas conexiones no dejan sin correo a las demás; la página no dice que un correo llegó si no lo sabe | Escritas antes y fallando en `main` |
| R2 | Quién toca la dirección se sacó de los flujos y de la función, no de la memoria | `test_the_privacy_text_names_everyone_who_handles_the_address` |
| R3 | Dos decisiones con sus alternativas. Detalle abajo | Las de cada una |
| R4 | Cinco dudas sobre lo que manda el flujo y cuánto, abajo | Las de cada fila |
| R5 | `correo-corto.js`, `boletin-subs.js`, `boletin.js`, `boletin-confirmar.js` y `build.mjs` | Las mismas |
| R6 | Las pruebas nuevas, corridas contra el código anterior, fallan; el flujo se corre en n8n de verdad, hasta la puerta de Gmail | `n8n/test/e2e-confirmar.sh`, en el flujo `n8n` de GitHub |
| R7 | Qué pasa si el sitio se publica antes que el flujo nuevo, o al revés: el sitio manda también los campos del flujo anterior; el flujo nuevo rechaza, con el motivo escrito, un pedido sin tipo | `e2e-confirmar.sh`, pedido sin tipo |
| R8 | Informe en el PR. Sin verificar: el envío real por Gmail y la lectura legal del aviso de privacidad, que le toca a un abogado | Sin prueba: es un informe |

**Decision red team: qué manda el flujo de confirmación y cuánto**

Alternativas: firmar el HTML que manda el sitio; una lista de textos permitidos; que el flujo escriba el correo y el sitio
mande solo el tipo y la clave (elegida). Para los topes: solo por conexión; un reto visual de un tercero, que agrega un
servicio y otro dato personal; por conexión, por red y con la mitad del día reservada a conexiones nuevas (elegida).

1. ¿Y si se filtra el secreto del disparador? Fixed: solo se puede pedir uno de los tres correos escritos en el flujo, y
   hay un tope por día (`e2e-confirmar.sh`).
2. ¿Y si el texto del sitio y el del flujo se separan? Trade-off T105. Los dos salen de `correo-corto.js`.
3. ¿Y si alguien cambia de dirección en cada pedido? Fixed: en IPv6 se cuenta el /64 y el /48, no cada dirección
   (`boletin-subs.test.mjs`).
4. ¿Y si el tope por red frena a quien no hizo nada? Trade-off T104. El mensaje lo dice y ofrece otra forma.
5. ¿Y si el sitio tiene otra dirección? Fixed: el flujo la toma de `N8N_SITE_URL`, como los demás (`lib.test.mjs`).

**Lo que enseñó:**

- El enlace del formulario a «Sus datos» abría la portada: el sitio lee toda dirección con `#` como una pestaña. Ninguna
  prueba lo pulsaba.
- El aviso de privacidad nombraba menos servicios de los que tocan la dirección, y ninguna prueba lo comparaba con el
  camino real. Ahora una prueba saca de los flujos quién manda el correo, y otra compara lo que el texto dice guardar
  con las columnas de la tabla.
- «Le llegó un correo» se decía también cuando esa dirección ya había gastado sus tres del día y no salía ninguno. La
  respuesta es la misma para todos a propósito, así que la frase tiene que ser cierta para todos.

**Queda pendiente:**

- Volver a importar los dos flujos del boletín en n8n, después de publicar el sitio. Al hacerlo se quitan del pedido los
  campos del flujo anterior.
- Quién responde por los datos y a qué dirección escribir, la revisión de un abogado, y si hay que escribir a quienes se
  anotaron con el texto anterior.

**Lo que pidieron las revisiones (SEC+PRL y QRE+ADV+UXA, sin veto), y se hizo:** un correo que no salió no le quita el lugar a quien
reintenta; un pedido rechazado por el tope del día no gasta los intentos de la dirección, así el cuarto no termina en un «le llega»
sin correo; confirmar dos veces dice «ya estaba confirmada»; la página dice qué aviso mostró y una pestaña vieja queda como v1; el
aviso cuenta que el servidor de envíos también guarda copias de la lista; y el tope por red deja una línea en el registro.

## 2026-12-25 · La franja de la portada detuvo la publicación

Al unir el cambio que sigue, la corrida que publica falló en `test_home_answers_before_the_freshness_panel_on_a_phone`: con
los datos de ese día (cinco peligros en rojo) la franja nueva medía unos 240 px y el estado del ENFEN empezaba a 583 de 664. El
sitio anterior siguió en línea, con sus niveles equivocados. Las pruebas del PR usan la publicación de prueba, que tiene pocos avisos.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La franja contaba nombres de departamentos (más de diez, se dice cuántos). Con cinco peligros, sus títulos, lo que viene y las dudas ocupan más que los nombres. Además, el día con más avisos es el día en que no publicar cuesta más | La corrida 51763019885 |
| R1 | Meta: que la franja quepa con cualquier combinación de avisos y no esconda ninguno | `CABEN` y las dos pruebas de abajo |
| R2 | Rutas: quitar o aflojar la prueba (esconde el problema); bajar la franja bajo el ENFEN (el rojo deja de ser lo primero); o decir lo mismo de lo más completo a lo más corto y usar la primera forma que cabe. La tercera | |
| R3 | Ceden en este orden: los nombres de los que vienen, las razones de la duda, los nombres de ahora donde hay más de tres. Todo está en el detalle, y su título lo dice. La alerta de tsunami de la DHN no se acorta | `avisos-hoy.test.mjs`: «si no cabe, dice cuántos» |
| R4 | En el teléfono la portada ya no lleva la línea «Estados oficiales y mediciones recientes»: es un renglón menos antes de lo urgente | `test_la_franja_cabe_en_un_telefono` |
| R6 | 1 500 combinaciones al azar: ninguna pasa de `CABEN` letras y ningún departamento falta en el detalle. En el navegador, cinco noches cargadas | «con cualquier combinación de avisos…» |

## 2026-12-25 · Quién mueve un aviso oficial y cuánto se guarda del ingreso a las consolas

Encargo del propietario: cerrar los puntos abiertos del inventario de T5. Esta entrada cubre las consolas. Sale de una rama más
grande que sigue en revisión, para que se pueda fusionar aparte. Puertas: G1, G2, G3a, G4, G6 y G7. Roles: QRE, SEC, ADV, PRL, DOM y UXA.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se comprobó cada punto en el código antes de tocarlo | Las de abajo, que fallan en `main` |
| R1 | Metas: una corrección de un revisor no cambia el lugar de un aviso oficial; la IP del registro tiene plazo y la página lo dice | `test_geo.py`, `geo_console.test.mjs` |
| R3 | Dos decisiones con sus alternativas. Detalle abajo | Las de cada una |
| R4 | Cinco dudas por decisión, abajo | Las de cada fila |
| R5 | `geo-console.js`, `sesion.js`, `geo_overrides.py`, `severity.official_warning` y la consola | Las mismas |
| R6 | Las reglas se comprueban en la consola y otra vez en la actualización diaria, sin la consola | `test_the_last_alerts_keep_their_place_corrections` |
| R7 | Si la lista de avisos oficiales no se puede leer, la consola no guarda nada y lo dice; el sitio sigue con lo último aplicado | `geo_console.test.mjs` |
| R8 | Informe en el PR. Sin verificar: la lectura legal, que le toca a un abogado | Sin prueba: es un informe |

**Decision red team: quién mueve un aviso oficial**

Alternativas: que la corrección de un revisor espere el visto bueno de quien administra; que solo valga hacia más
departamentos y nunca hacia menos; que solo la cuenta que administra pueda hacerla (elegida).

1. ¿Y si alguien se salta la página y escribe a la API? Fixed: lo decide el servidor, y también la actualización diaria
   al leer las correcciones guardadas (`test_geo.py`, `geo_console.test.mjs`).
2. ¿Y si una corrección vieja de un revisor ya está guardada? Fixed: la lectura no la aplica y abre una incidencia.
3. ¿Y si quien administra no está, o su cuenta cambia de nombre o de rol? Trade-off T101 y Trade-off T103.
4. ¿Y si hay tantas noticias que el aviso no cabe en la lista de la consola? Fixed: la lista de avisos oficiales se arma
   con todos los de los últimos 120 días, no con los que caben (`test_geo.py`).
5. ¿Y si el error lo comete quien administra? Fixed: cada cambio suyo sobre un aviso oficial que sigue en el mapa abre una
   incidencia (`override-moved-warning`).

**Decision red team: cuánto se guarda del ingreso a las consolas**

Alternativas: no guardar la IP; guardar un código que cambia cada día, que no sirve para ver si dos ingresos vienen del mismo
lugar; borrarla a los 30 días (elegida).

1. ¿Y si un ingreso ajeno se descubre después? Trade-off T102.
2. ¿Y si alguien escribe otra cosa en la casilla del nombre? Fixed: el nombre de un ingreso fallido que nunca fue de
   una cuenta no se guarda (`geo_console.test.mjs`).
3. ¿Y si nadie entra y la limpieza no corre? Fixed: la mueven también la lectura diaria y el envío de cada hora.
4. ¿Y si la limpieza falla? Fixed: va aparte; el ingreso y la lectura salen igual y se reintenta.
5. ¿Y si el secreto de cuentas está mal pegado y parece que no existe ninguna? Fixed: sin cuentas no se borra ningún
   nombre.

**Lo que pidieron las revisiones (QRE, SEC+PRL, ADV+UXA y DOM, sin veto), y se hizo:** la consola dice «No se aplica» de una
corrección retenida y se la deja pendiente a quien administra; sin cuentas legibles la API responde 503 y vale la publicación
anterior; una corrección sin la marca de quién la hizo (la primera publicación lee la consola anterior) se retiene sin culpar a
nadie; el «peligro inminente» del COEN también es un aviso; el lugar que puso una corrección retenida no se reusa; los plazos se
prueban con días escritos a mano, a los dos lados del límite; y el aviso de ingreso dice que las copias de seguridad tardan más.

**Queda pendiente:** que un intento rechazado sobre un aviso oficial deje rastro en el registro de cambios, y que un revisor pueda
proponer un lugar que espere el visto bueno.

## 2026-12-25 · El nivel es del lugar y del día, en todo el Boletín

Ocho personas simuladas usaron todas las pestañas en copias locales. La que hizo de vecina de un departamento amarillo
halló que «Cuándo» lo pintaba de rojo. Es un encargo del propietario (usar cada flujo hasta que quede limpio y buscar la
causa), y era urgente: el Boletín publicado lo decía en ese momento.

| Falla, con la edición N° 87 | Qué veía la persona | Prueba que falla sin el arreglo |
|---|---|---|
| Un nivel de otro lugar | «Cuándo» pintaba 19 departamentos de rojo; la tabla de la misma página decía 5. La fila de un departamento amarillo decía «Nivel 4» | `test_every_part_of_the_bulletin_gives_each_department_its_own_level` |
| Un nivel de otro día | «Rojo hasta el sábado 26» en Cajamarca y La Libertad, donde el rojo terminaba el jueves 24. Lo mismo en el texto de WhatsApp | `test_until_is_the_end_of_that_level_in_that_department` |
| Un plazo vacío | «Próximas 24 h» y «De 24 a 72 h» sin ningún departamento, con avisos vigentes por dos días más | `test_each_window_has_the_highest_level_of_its_hours` |
| Los colores de ayer | El SENAMHI cambia a las 00:00 y la edición es de las 23:37: hasta el mediodía se veían los niveles del día anterior | `test_moments_give_at_each_hour_what_a_new_edition_would_give` |
| Un aviso sin mapa para hoy | Con sus días de mapa terminados y la vigencia aún en curso, daba su nivel más alto a todo departamento que nombra | `test_a_warning_whose_map_days_are_over_gives_no_level_to_any_place` y su par en `zona.test.mjs` |
| Un dibujo tomado por todo el departamento | Una franja de nivel 4 en el norte de Lambayeque ponía «Nivel 4» en todos sus distritos en «Mi zona» | `test_a_drawn_warning_covers_only_the_districts_of_its_drawing` |
| El mapa y su filtro | En el mapa de alertas, los círculos de la versión B, las cuencas y el filtro «Rojo» usaban el nivel del aviso entero | `test_site_and_map_agree_with_the_bulletin_at_every_moment` |

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `AGENT.md`, sección 6: es la tercera vez. El 17 y el 18 de diciembre se arregló el color de cada departamento (primero por lugar, después por día), y cada arreglo tocó solo la parte que alguien había visto mal. Las demás siguieron con el nivel del aviso entero | La fila nueva de la sección 6 |
| R1 | Meta: que ninguna parte del sitio dé a un lugar un nivel de otro lugar o de otro día. Puertas: G0b, G4, G6, G7 y G9. Roles: DOM, ADV, UXA y QRE | La tabla de arriba |
| R2 | Una sola cuenta: tramos (desde, hasta, nivel) por aviso y departamento, y todo lo demás se lee de ahí (`enso/plazos.py`) | El mismo aviso real, el N° 533, contado aparte desde sus zonas (`_expected`) |
| R3 | Rutas, abajo | Las mismas |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | `plazos.py` es nuevo. `timeline`, `segments` y `events` de `boletin.py` lo usan; `alertmap.js`, `boletin.js`, `zona.js` y `lib/zones.js` siguen la misma regla | Las mismas |
| R6 | 70 mutaciones en `plazos.py`, `boletin.py`, `senamhi_idesep.py`, `boletin.js`, `zones.js`, `zona.js` y `alertmap.js`. En la primera pasada sobrevivieron 11 y en la segunda 12, casi todas en el mapa, y cada una dejó una prueba nueva. Queda una que no cambia ningún resultado: la hora con que se busca el fin de un nivel, porque a cada momento los avisos ya llegan sin los días que terminaron | `test_nivel_del_lugar.py`, `boletin.test.mjs`, `alertmap.test.mjs`, `zona.test.mjs` |
| R7 | A la hora exacta de cada cambio y siete minutos después; un minuto antes y uno después del fin de cada nivel; un aviso sin fecha de fin; dos avisos del mismo nivel; una edición de antes, sin momentos; la pestaña abierta toda la noche | `test_nivel_del_lugar.py`, `boletin.test.mjs` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**Rutas comparadas**

| Decisión | Rutas | Elegida |
|---|---|---|
| Cómo tener los niveles de después de medianoche | Mover la actualización a las 00:10; calcular los niveles en el navegador; o dejarlos hechos en la edición de la noche | La tercera (T63). La primera no cubre los avisos que cambian a otra hora ni una corrida que falla; la segunda hace dos cuentas de lo mismo, que es la causa de esta falla |
| Qué se dice cuando vence el último aviso de un departamento | Verde, «sin avisos»; o lo último, marcado como vencido | La segunda (T64): nadie volvió a mirar las fuentes |
| El nivel del aviso cuando sus mapas no llegan al que dice la institución | El de los mapas; o el de la institución | El de la institución, y a cada departamento el de su zona. Solo baja si los mapas sí lo dieron un día que ya pasó |

**Lo que hallaron las pruebas de navegador**, con la edición del 10 de noviembre servida hoy: con todos los avisos vencidos y
sin una edición nueva, la frase del Boletín decía «Ningún departamento tiene avisos oficiales», y «Qué se viene», «Ninguna
institución tiene hoy un aviso». Nadie había vuelto a mirar las fuentes: era la misma falsa calma que T64 quería evitar,
dicha en otra parte de la página. Ahora las tres frases (resumen, «Qué se viene» y WhatsApp) dicen que los avisos de esta
edición ya vencieron y que falta la próxima (`test_no_text_says_there_are_no_warnings_when_nobody_looked_again`). Además,
con los plazos llenos, la ficha impresa pasaba a dos hojas; vuelve a caber en una, también con los 25 departamentos en
los cuatro plazos y con la letra ancha.

**Lo que halló la segunda revisión** (el mismo día, sobre `a474e801`; la terminó otra sesión con el código de ese commit):

| Falla | Qué veía la persona | Prueba que falla sin el arreglo |
|---|---|---|
| «Verde» con avisos rojos | El filtro «Verde» del mapa listaba los avisos naranjas y rojos en los departamentos donde aún no empezaban | `alertmap.test.mjs`: «"Verde" no lista un aviso naranja o rojo que aún no empieza» |
| Un lugar con un nivel ajeno, en las frases | «Nuevo aviso (nivel 4): lluvias en Amazonas, Áncash y Apurímac», en «Qué cambió», «Qué se viene», el correo y WhatsApp. Eran los tres primeros por orden, y ninguno estaba en rojo | `test_a_text_never_gives_a_warnings_level_to_a_place_that_does_not_have_it` |
| Un departamento nombrado que desaparecía | Con los distritos del dibujo, el peligro extremo de incendios perdía Ica y Tacna (capa real) | `test_a_named_department_never_drops_out_of_a_drawn_warning` |
| Un «Ahora» de ayer | Pasada la medianoche, WhatsApp decía «Cajamarca sube a rojo» y, bajo «Ahora», Cajamarca en naranja | `test_the_shared_text_after_midnight_says_since_when_and_drops_what_no_longer_holds` |
| El rojo de mañana, callado o dicho como de hoy | El texto para compartir no decía qué departamentos llegan a rojo, y contaba como «en rojo» a los que aún no empiezan | `test_the_counts_say_which_ones_have_not_started_and_the_text_says_what_is_coming` |
| El resumen del mapa | «El nivel más alto ahora: Nivel 4» con un aviso que hoy era naranja y rojo mañana | `alertmap.test.mjs`: «el resumen dice el nivel de hoy donde es hoy» |
| Un día con el mapa vacío | La página volvía al nivel del aviso entero en todos los departamentos; el Boletín, no | `test_a_day_whose_map_covers_no_district_does_not_bring_back_yesterdays_level` |

La pestaña abierta pasada la medianoche tiene ahora una prueba en el navegador
(`test_the_bulletin_left_open_past_midnight_changes_by_itself`). 20 mutaciones más, todas detectadas.

**Lo que hallaron la tercera y la cuarta** (una del Boletín y otra del mapa; las dos aprobaron con cambios y volvieron a
confirmar los niveles y las fechas, con unos 2 300 avisos sintéticos contados aparte). Casi todo era lo mismo por el otro
lado: un nivel correcto dicho de un modo que se lee como calma.

| Falla | Qué veía la persona | Prueba que falla sin el arreglo |
|---|---|---|
| El rojo que viene, dicho como baja | «Lima baja de rojo a amarillo» la víspera de su rojo, y «sin avisos rojos ni naranjas» en el asunto del correo | `test_a_red_that_is_coming_is_never_told_as_going_down_or_as_calm` |
| «Hasta el jueves» a secas | No decía que el viernes sigue en naranja, o que el rojo vuelve el sábado | `test_what_follows_the_level_of_today_is_said`, `boletin.test.mjs` |
| Avisos sin nivel, callados | «0 en rojo, 0 en naranja, 0 en amarillo» con avisos vigentes sin nivel | `test_warnings_without_a_level_today_are_not_told_as_no_warnings` |
| La copia sin mapas | La del INDECI devolvía al aviso el rojo de un día que ya pasó | `test_a_copy_without_maps_does_not_bring_yesterdays_red_back` |
| «Varios niveles» | Un aviso del COEN con zonas en rojo iba detrás de un amarillo y se avisaba al día siguiente | `test_a_warning_whose_level_is_only_in_its_maps_goes_by_its_maps` |
| Una fecha 9999-12-31 | Detenía el Boletín entero | `test_a_date_that_means_no_date_does_not_stop_the_bulletin` |
| Dos zonas del mismo nivel que se pisan | Se borraban una a otra donde coinciden | `test_two_zones_that_overlap_do_not_erase_each_other_and_a_hole_stays_a_hole` |
| Un dibujo roto | Dejaba sin zonas a todos los avisos | `test_a_broken_drawing_leaves_the_other_warnings_with_theirs` |
| Los filtros del mapa | «Rojo · Próximas» no traía el rojo de mañana, y un departamento en naranja se anunciaba «sin avisos» con el filtro «Rojo» | `alertmap.test.mjs`: «"Rojo" con "Vigentes ahora"…» y «con un filtro, un departamento…» |
| La etiqueta de un aviso | «Nivel 4 · Vigente» en un aviso que fue rojo solo ayer | `alertmap.test.mjs`: «un aviso rojo solo ayer…» |
| La portada sin fuentes | Si ninguna fuente respondía, callaba el rojo que ya se sabía y que el mapa seguía mostrando | `avisos-hoy.test.mjs` |

**Lo que halló la quinta**, sobre esos arreglos: aprobó con cambios. Los niveles y las fechas coincidieron con su propia cuenta en
54 112 comparaciones del Boletín y 4 800 del mapa. Uno de los arreglos traía su propia falla: al decir bien que el rojo de hoy termina hoy, la
franja de la portada callaba el mismo aviso cuando vuelve a rojo dos días después (`avisos-hoy.test.mjs`: «el rojo de hoy
termina hoy aunque vuelva dentro de dos días»). También: el asunto del correo callaba el rojo de mañana si hoy había un
naranja; «sube a rojo» se decía de un rojo que aún no empieza; el paso de amarillo a naranja no estaba en WhatsApp; y un
hueco borraba lo que otra zona del mismo nivel cubre. Cada uno tiene su prueba en `test_nivel_del_lugar.py`.

**Queda pendiente**, de antes de este cambio: el correo que junta varias ediciones (`consolidate`, n8n) vuelve a escribir
«baja de rojo a amarillo» en la víspera de un rojo, y arreglarlo obliga a importar de nuevo los flujos; si `feed.json` no llega, «Mi zona» no lo distingue de un lugar sin avisos; «Mi
zona» y la lista de Noticias no se repasan solas con el reloj; y una copia del INDECI sin zonas y sin número pinta en «Mi
zona» todo el departamento. 56 mutaciones más: seis sobrevivieron al principio; cinco dejaron una prueba y una no cambia nada.

### Decision red team

1. Una cuenta única equivocada se equivoca en todas partes a la vez. Fixed: la prueba no usa esa cuenta; suma los niveles desde las zonas del aviso real con otro código, y exige lo mismo en el Boletín, el mapa, los círculos, las cuencas y el filtro, a cada hora en que algo cambia.
2. Los momentos dicen para mañana lo que las fuentes dijeron anoche, y un aviso nuevo de la mañana no está. Fixed: el encabezado dice el corte y desde qué hora son los niveles; los momentos no quitan el aviso de edición vieja. Trade-off T63.
3. El correo de las 7:00 lleva los niveles de las 23:37, no los de medianoche. Gap: lo arma n8n con otro programa y necesita su propia prueba de punta a punta; prueba propuesta: el correo de las 7:00 con la edición N° 87 dice 3 en rojo y no 5.
4. Un aviso del INDECI (N° 357) llega sin nivel y con zonas que sí lo tienen: el aviso sale «Sin nivel» y sus departamentos con color. Gap: corregirlo en el lector, donde se asigna el nivel; prueba propuesta, el N° 357 con el nivel más alto de sus zonas.
5. «Sin nivel para hoy» puede leerse como que ya pasó. Does not apply al Boletín, que lo pone en gris y no en verde. En «Mi zona» y Noticias lleva la explicación al lado («el aviso sigue vigente, pero sus mapas solo dan el nivel de días que ya pasaron»).

## 2026-12-25 · Primera ronda automática: otras ocho fallas del sitio

Encargo del propietario: cada 6 horas, usar el sitio como una persona, tratar de romperlo y arreglar lo que se halle. Un
programa (`tools/rondas`, en su propio PR) dio 510 pasos al azar en una copia local con los datos publicados el 25 de
diciembre, con la red cortada, archivos que no llegan y pantallas de teléfono. Aparte, una lectura del sitio en vivo
buscó qué le falta a alguien con un aviso rojo. La más grave, un rojo escondido en «Mi zona», salió antes en su propio
cambio (la entrada que sigue). Estas son las demás, todas reproducidas a mano.

| Falla | Qué veía la persona | Prueba que falla sin el arreglo |
|---|---|---|
| La portada callaba | Con avisos rojos en 8 departamentos, la portada no decía nada de ellos | `test_la_portada_dice_el_rojo_en_la_primera_pantalla_del_telefono` |
| Sitio muerto por un corte | Si `dashboard.json` no llegaba la primera vez, las pestañas cambiaban la dirección y no la página, hasta recargar a mano. Si el servidor no contestaba, «Cargando» para siempre | `test_el_boton_revive…`, `test_tocar_otra_pestana…`, `test_reintenta_sola…`, `test_un_servidor_que_no_contesta…` |
| Una falla dicha como falta de datos | Sin `weekly.json`, Océano decía «Sin datos observados para este periodo»; sin las notas de los medios, Noticias no decía nada | `test_un_archivo_que_no_llega_se_dice_y_se_reintenta`, `test_un_corte_de_un_segundo_se_resuelve_solo` |
| El toque en un gráfico | En un teléfono, tocar cualquier punto mostraba siempre el último mes | `test_el_cuadro_dice_el_mes_tocado_y_cabe` |
| El cuadro del gráfico, cortado | El valor quedaba fuera de la pantalla y la página se ensanchaba de 390 a 415 px | La misma |
| Pestaña mal marcada con mala red | El menú decía «Resumen» varios segundos en la dirección de otra pestaña | `test_el_boton_revive_el_sitio_en_la_pestana_pedida` |
| Dos niveles para el mismo lugar | La tarjeta «Su lugar» de la portada decía «Naranja» con un aviso que en «Mi zona» era «Amarillo aquí, luego Rojo» | `zona.test.mjs`: «la tarjeta de la portada no dice un nivel menor» y «escribe el nivel de hoy y, aparte, el que viene» |
| El nombre del sitio, tapado | A 320 y 370 px, y de 561 a 860 px, los botones tapaban «Observatorio»; a 360 px la cabecera crecía 24 px al llegar los botones y empujaba la página (CLS 0,09) | `test_el_nombre_no_queda_bajo_los_botones…` |

También se corrigió «Los 1 datos de esta vista» y «Callao y Ica».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `AGENT.md` sección 6: la fila de los niveles que se pintan sin haberse leído. La primera versión de la franja la repitió; ver «Lo que halló la revisión» | «si faltó una fuente, un nivel o la lectura es vieja, dice que no lo sabe» |
| R1 | Meta: que un rojo se vea primero y que una falla de red se diga como falla de red. Puertas: G0b, G4, G6, G7 y G9. Roles: QRE, UXA, DOM, ADV y DSV | La tabla de arriba |
| R2 | El nivel sale de las mismas funciones que el mapa de alertas (`prepare`, `depState`): la portada y el mapa no pueden diferir. El plazo de cada rojo, de las zonas del aviso en cada departamento. Los teléfonos ya estaban en el Asistente, con su fuente (gob.pe/547); ahora los dos leen la misma lista | «cuenta los departamentos en rojo de ahora», con el aviso N° 522 real, y «con los avisos reales del 24 de diciembre», con el N° 533 y el N° 1956 |
| R3 | Rutas, abajo | Las mismas |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | `avisos-hoy.js` es nuevo; el resto son cambios en `app.js`, `zona.js`, `charts.js` y `app.css` | Las mismas |
| R6 | 127 mutaciones de la franja y de la tarjeta «Su lugar», todas halladas. En cada versión sobrevivieron varias al principio, y cada revisión encontró otras que yo no había imaginado | Las de `avisos-hoy.test.mjs` y `zona.test.mjs` |
| R7 | La página sin publicación, con una vacía, sin avisos, sin fuentes, con una fuente caída, con el aviso vencido o por empezar, a las 12 horas y un minuto de la lectura, con una copia de 36 horas y un minuto, y con la página abierta toda la noche | Las de `avisos-hoy.test.mjs`, `test_avisos_hoy.py` y `test_red_que_falla.py` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**Rutas comparadas**

| Decisión | Rutas | Elegida |
|---|---|---|
| Cómo decir que un archivo no llegó | Corregir el texto de cada vista (12 lugares, y el siguiente se olvida); o decirlo una vez en `load()`, por donde pasan todos | La segunda, con un botón que vuelve a pedirlo |
| De dónde sale el rojo de la portada | Calcularlo al publicar; o en el navegador con `feed.json` | El navegador: un aviso puede empezar o vencer entre dos publicaciones. Cuesta bajar `feed.json` en la portada (T60) |
| Qué dice la franja sin rojo | «No hay avisos en rojo»; nada; o cuántos leyó y que ninguno está en rojo | La tercera. La primera es falsa cuando algo no se leyó; con la segunda no se sabe si la página lo revisó |

**Lo que halló la revisión.** Tres revisiones independientes vetaron la primera versión, y tenían razón. La franja decía
«Ahora no hay avisos oficiales en rojo» en tres casos en que el sitio no lo sabía: con una amenaza de tsunami que su
fuente publica sin departamento, con avisos cuyo nivel no se pudo leer (lo que pasó el 17 y 18 de diciembre) y con una
lectura de varios días. Además daba un solo peligro por departamento (el rojo del río Chira en Piura no salía) y no decía
quién dio el aviso ni hasta cuándo. Y la franja de «no llegó una parte de los datos» se iba antes de tiempo. Las pruebas
de la primera versión no veían ninguno, porque se escribieron con los mismos supuestos que el código.

**Lo que halló la segunda.** Dos de las tres volvieron a vetar, otra vez con razón:

- Un solo plazo para cinco departamentos. La franja decía «hasta el sábado 26» y, en las zonas del aviso N° 533, el rojo
  de Cajamarca y La Libertad termina el jueves 24 y el de Lambayeque, el viernes 25. Ahora cada departamento lleva el fin
  de su rojo, y cada institución va en su línea: juntar dos plazos crea uno que nadie dio.
- Se pintaba una vez. Abierta a las 22:34, a las 6:34 seguía diciendo que no había ninguno, con el rojo ya en vigor desde
  medianoche. Ahora se repasa cada minuto con el archivo que ya tiene.
- Una copia de seis días contaba como leída hoy, porque la fuente figura como «respondió». Ahora pasa a duda a las 36 horas.
- Dos fuentes oficiales que no coinciden (`levelConflict`) y la DHN mientras evalúa un tsunami también son dudas.
- «Su lugar» escondía el naranja de hoy detrás de «Amarillo aquí, luego Rojo». Ahora dice los dos.
- Un río en rojo por poca agua salía como «Ríos e inundaciones», y un tsunami como «Sismo o tsunami».

**Lo que halló la tercera.** Dos vetos más, y también con razón:

- Un plazo que decía lo contrario de lo que pasaba. La víspera del aviso N° 533, Piura salía «hasta el jueves 24, 12:00»
  por el aviso de 24 horas, y el N° 533, rojo allí hasta el sábado 26, no aparecía en ningún lado: la franja callaba todo
  rojo futuro de un peligro que ya estaba en rojo. Ahora dice «hasta el jueves 24, 12:00, y sigue con otro aviso hasta el
  sábado 26, 23:59».
- La DHN «todavía evalúa» aunque su boletín siguiente ya hubiera dicho «no genera tsunami» o hubiera dado la alerta.
  Ahora cuenta solo el de número más alto de cada sismo, y una alerta de la DHN va primero en la franja. Se prueba con los
  ocho boletines reales de Kamchatka (2025) y Panamá (2026).
- La duda por dos niveles distintos buscaba la palabra «rojo», y el mapa del SENAMHI escribe «Nivel 4». La prueba usaba
  una etiqueta que ninguna fuente escribe; ahora compara con la tabla de `severity.py`.
- Los rojos que vienen solo estaban en el detalle si ya había uno. Ahora van a la vista. La víspera, el peor caso hallado,
  la franja mide 261 px en un teléfono de 390 × 664 y la tarjeta del ENFEN empieza a 614.
- Una copia de los avisos de quebradas de más de 24 horas no puede traer uno vigente, y no ponía nada en duda hasta las 36.
- Cada institución con su palabra: «Peligro extremo», «Nivel 4», «Amenaza de tsunami». La copia que difunde el INDECI de un
  aviso del SENAMHI se nombra así. Las horas son fijas («jueves 24, 22:29») y no «hace 3 h», que envejece y repintaba.

**Lo que halló la cuarta.** Las tres hallaron, cada una por su lado, la misma falla, creada por el arreglo anterior:

- Si el boletín más nuevo de la DHN no se podía leer, borraba la alerta de tsunami del anterior y la franja quedaba azul:
  «Este sitio no leyó ningún aviso oficial vigente». Solo la DHN termina una alerta, no una falla de lectura. Ahora la
  alerta sigue y además se dice que el último boletín no se pudo leer. Los 213 boletines guardados se leen bien; la DHN
  ya cambió una vez una frase y un boletín quedó sin nivel (`hazardparse.py`).
- Con una alarma de la DHN, la caja era ámbar y la frase siguiente decía «Ninguno… está en rojo». Ahora la caja es roja y
  dice «Ninguno de los otros».
- «En rojo ahora: Lima. Llega a rojo: Lima» parecía un error: ahora dice «Otro aviso en rojo». Si solo se ven cuentas, el
  título del detalle empieza por «Dónde». Una lectura de hace más de seis días lleva su mes.

La quinta aprobó con cambios, ya hechos: una alerta tampoco la borra un boletín posterior que «todavía evalúa»; si la duda
es de un tsunami, el enlace a la vista es el de la DHN y no los del SENAMHI y el INDECI; los rojos de ahora conservan sus
nombres aunque los que vienen sumen más de diez; una alarma de la DHN lleva los teléfonos. Y por debajo de 360 px la
cabecera dice «ENSO Perú» en vez de quedarse solo con el logo. La sexta pidió que, con otro peligro ya en rojo, el enlace a
la DHN también quede a la vista: estaba solo dentro del detalle.

La revisión automática del PR halló otra: Metodología y «Mi zona» pedían un archivo después de esperar otro. Si la persona
se iba en el medio y ese archivo fallaba, la pestaña nueva decía que le faltaba uno que no usa
(`test_lo_que_una_vista_pide_despues_de_irse_no_le_falta_a_la_otra`).

Lo que se repite en las tres primeras revisiones: probé con avisos inventados, de una sola zona y un solo día, o de a uno. Los
reales traen tres días con mapas distintos y se encadenan. Desde ahora la franja se prueba con los avisos rojos reales del
24 de diciembre, juntos y en la víspera, y con los boletines reales de la DHN. La cuarta agrega otra: al arreglar «lo
viejo no debe tapar lo nuevo», faltó preguntar qué pasa cuando lo nuevo no se lee.

**Lo que halló la corrida completa en GitHub.** Tres fallas en 509 pruebas de navegador, que aquí pasaban:

- La cabecera, otra vez. Sus equipos usan una letra 10 % más ancha, y a 360 px el botón de la versión tapaba el nombre. Una
  persona con otra letra ve lo mismo. Al medir todos los anchos salió una falla más vieja y peor: entre 561 y 860 px
  (tabletas, teléfonos echados) los botones con su texto tapaban «Observatorio ENSO Perú»: hasta unos 750 px con la letra
  de este equipo, y hasta 860 con la ancha. Ahora van
  solo con su ícono hasta 880 px. La prueba mide 20 anchos con las dos letras, y halló las cinco mutaciones del estilo.
  La revisión siguiente halló que ese arreglo traía su propia falla: entre 375 y 399 px la cabecera volvía a crecer 6 px al
  llegar los botones (CLS 0,104; el límite es 0,1). Ahora el alto no depende de si el nombre se parte en dos renglones, y
  la prueba de la cabecera lo exige en cada ancho.
- Una prueba vieja cortaba una sola petición y esperaba ver «No disponible». Ahora el sitio la repite solo y ese corte ya no
  se ve; la prueba corta las dos y sigue exigiendo que el archivo cargue sin recargar la página.
- El tutorial se quedó 30 segundos en el paso 12 de «Memoria de desastres». Gap: no se pudo repetir, ni con esa letra, ni con
  el procesador seis veces más lento, ni en 60 corridas con el equipo saturado. En ese lapso la página casi no contestó a la prueba, así que parece un equipo
  ocupado y no una espera sin fin, pero no está demostrado. Si vuelve a salir se trata como falla del tutorial.

Gap: un boletín de la DHN que no trae la hora del sismo lleva la hora en que se leyó, y con el archivo lleno puede quedar
solo, sin la cancelación que vino después. No pasa con los datos de hoy. Va con el cambio de los tsunamis, que toca ese
lector (`sourcefeed.py`); prueba propuesta: los seis boletines de Kamchatka con el archivo lleno.

### Decision red team

1. «Rojo en 8 departamentos» se puede leer como lluvias en los ocho, y Lima estaba en rojo por incendios forestales. Fixed: la franja agrupa por peligro («dice de qué es cada rojo»).
2. El rojo es de una parte del departamento y la gente entiende que es todo. Fixed: dice «en zonas de» y enlaza el mapa. Gap: no se ha probado con personas. Prueba propuesta: cinco personas, en su teléfono y con un rojo en curso, contestan «¿hay un aviso rojo donde vive, de qué y quién lo dio?», con la franja y sin ella.
3. Los avisos de «precipitaciones para 24 horas» del SENAMHI llegan sin peligro asignado (`hazards: []`). Fixed para la franja, que lo busca en el título. Gap: falta corregirlo en el lector (`news.hazards`), porque también quita la etiqueta en Noticias; cambia el Boletín, así que va en su propio cambio. Un aviso con varios peligros (lluvias y viento) sale con el que deja menos tiempo: Trade-off T62.
4. La franja llega después de la cabecera, puede empujar la página y bajar el estado del ENFEN. Fixed: en un teléfono el detalle empieza cerrado y el estado sigue en la primera pantalla; con los datos del día empuja 20 px a 390 px y 43 px a 360 px (CLS menor de 0,02; el límite es 0,1).
5. La página abierta de otras vistas («Mi zona») también queda con la hora en que se abrió. Gap: va en la próxima ronda; prueba propuesta, la misma de la portada con el reloj adelantado ocho horas.

## 2026-12-25 · Dengue: qué distritos mirar primero

Encargo del propietario: los proyectos de ciencia de datos conversados con especialistas, con un modelo de teoría, pruebas hacia
atrás en varios periodos y el registro de lo dicho contra lo ocurrido. Este es el del dengue: los especialistas dijeron que un mapa
de casos no les alcanza para decidir. El método y sus cifras están en [dengue](tablero/dengue.md). Este PR trae los datos; la línea y
la página van en otro.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca (`AGENT.md`, sección 6): una fuente que cambia de forma en silencio, un vacío leído como «no hay», y cifras a medio llegar. Por eso cada lectura se suma contra la tabla nacional y «sin casos» se distingue de «no respondió» | `test_tablero_dengue.py` |
| R1 | Meta: decir dónde se esperan más casos y dónde puede empezar un brote, y ganar al mapa de casos en lo segundo. Puertas: G0, G0b, G1, G1b (dos fuentes nuevas), G2, G3a, G3b, G5, G6 y G7; con la página se abrirá G4. Roles: ARC, QRE, SEC, PRL, ADV, UXA, DOM y DSV | `test_tablero_dengue_entrena.py` |
| R1, G0b | Gap: la necesidad sale de una conversación con especialistas del equipo, sin fecha ni decisión concreta anotadas. No se sabe cuántos distritos puede atender quien use la lista. La prueba chica que lo resolvería: mostrarla a tres personas que deciden dónde intervenir y preguntar qué harían distinto que con el mapa de casos | Sin prueba: falta esa conversación |
| R2 | Cinco temas leídos y sus citas comprobadas por dos revisores aparte: de 70 hallazgos, 47 se confirmaron, 20 se corrigieron, 1 se refutó y 2 no se pudieron comprobar. Lo más parecido (Singapur y la costa norte del Perú) da poco margen sobre los casos recientes, y más en los inicios | Sin prueba: es lectura |
| R3 | Diez rondas de rutas, abajo | Las fechas de 2021 a 2026 de `den_modelo.json` |
| R4 | Diez formas de fallar, abajo | Abajo |
| R5 | Lector, modelo, listas, registro de aciertos y corrida diaria | Las del PR |
| R6 | 216 errores puestos a propósito, y las pruebas detectan todos. De los primeros 108, 4 pasaron sin que nada fallara (muchas semanas buenas tapaban las malas, los avisos del juicio no llegaban al documento, el umbral de los inicios y una condición que sobraba). Tras cada revisión se sumó al menos uno por cada límite nuevo | Las mismas |
| R7 | Un ajuste de temperatura con error de 10 °C tomaba 0,0 °C por dato faltante; ahora se equivoca en 0,75 °C. La fórmula del ajuste ignoraba un tope; corregida, el resultado no cambió | `test_tablero_dengue_entrena.py` |
| R7, revisión | Seis revisores en sesiones aparte vetaron cuatro puertas (G2, G3b y dos veces G5). Otros seis, sobre lo corregido, vetaron una (G6). Otros seis, sobre eso, ninguna, y un repaso corto de cinco tampoco. Lo que encontraron y cómo quedó, abajo | Abajo |
| R8 | Informe en el PR. Sin verificar: el acierto con listas publicadas de verdad, que recién se puede medir desde el 6 de febrero de 2027; y el primer cambio de año | Sin prueba: es un informe |

**Rondas de R3**

| Ronda | Pregunta | Respuesta |
|---|---|---|
| 1 | ¿Sirve un índice con pesos fijos de casos, agua, pobreza y clima? | No: sus 50 primeros captan 3,9 % de los casos; los del mapa, 69,9 % |
| 2 | ¿Un modelo gana al mapa de casos? | En los distritos con más casos, por 1 a 2 puntos; en los inicios, por 7 a 13 |
| 3 | ¿Suman el agua del censo, la lluvia y la temperatura del momento? | No de forma estable: el signo de la lluvia cambia de un año a otro |
| 4 | ¿Y los cortes de agua de la SUNASS? | No se ve asociación en las semanas siguientes |
| 5 | ¿Un modelo de teoría pierde contra árboles de decisión? | Empata en casos y pierde hasta 5 puntos en inicios |
| 6 | ¿Y de la quinta a la octava semana? | La ventaja crece, pero el rango es muy ancho: no se ofrece |
| 7 | ¿Aguanta el atraso de la notificación y las casillas tapadas? | Sí: cambia menos de un punto en casos y hasta dos en inicios |
| 8 | ¿Y con el brote de noviembre y diciembre? | Gana al mapa (63,7 contra 56,6 %), pero su número se queda corto |
| 9, tras la primera revisión | ¿Cuánto acierta la lista «puede empezar» tal como se publica, y no otra de 50 distritos? | Encuentra 55,6 % de los inicios, no el 59,5 % que decía el documento. Contra un mapa de dos semanas gana en 2023 y 2024; los demás años no hay una diferencia clara |
| 10, tras la segunda | ¿Y si «más casos» solo tiene distritos que ya tienen 10 casos, para que ninguno salga en dos listas? | Capta 68,1 % en vez de 68,4 %, con menos distritos en semanas tranquilas, y su ventaja sobre los mapas no cambia (2,1 y 0,8 puntos) |

**Lo que encontró la revisión**

| Hallazgo | Cómo quedó | Prueba |
|---|---|---|
| Un salto falso de la fuente se publicaba sin aviso, y su corrección se rechazaba después | Una lectura que cambia más de lo creíble espera a que tres cortes la repitan (T78); el salto de un solo distrito se avisa | `test_un_salto_que_dura_un_dia_no_entra_y_su_correccion_si`, `test_un_distrito_que_se_dispara_se_avisa` |
| Si fallaban las pruebas o la subida, no se abría ninguna incidencia | Un trabajo aparte mira la rama, no lo que armó la corrida; y el vigilante de cada 6 horas mira también el sitio | `test_que_falla_llega_a_la_vigilancia`, `dengue-vigila.test.mjs` |
| Las cifras no traían su intervalo ni su número de casos, y la de «puede empezar» era de otra lista | Todas salen de `den_modelo.json`, con intervalo, y miden la lista que se publica | `test_la_lista_publicada_se_cuenta_entera` |
| «Baja» acertó 43 de cada 100 veces en 2026 | Ya no se dice si un distrito sube o baja | `docs/tablero/contrato/dengue.schema.json` no lo admite |
| Unos 50 distritos con 10 casos o más no salían en ninguna lista | Lista `otros` | `test_mas_casos_y_otros_tienen_a_todos_los_que_ya_tienen_casos` |
| De lo pronosticado se podía deducir un conteo de 1 a 4 | El modelo ya no lo recibe | `test_restar_no_revela_lo_que_se_tapo` |
| En enero, las listas de diciembre quedaban sin comprobar para siempre | El año se cierra con el Observatorio, y una lista que ya no se puede comprobar se cuenta como perdida | `test_cerrar_el_anio_completa_diciembre_y_apaga_el_aviso` |
| La vigilancia del acierto solo miraba los casos, contra el mapa más fácil y con toda la historia junta | Mira casos y brotes, contra el mejor de los dos mapas y en las últimas doce semanas | `test_se_juzga_lo_de_ahora_y_no_lo_de_antes` |
| Faltaba el crédito de la temperatura (ERA5-Land) | En los documentos y en las licencias | `test_los_ejemplos_del_contrato_son_lo_que_escribe_el_programa` |

**Lo que encontró la segunda revisión, sobre lo corregido**

| Hallazgo | Cómo quedó | Prueba |
|---|---|---|
| Veto: en semanas tranquilas un distrito podía salir en dos listas, el contrato nuevo lo rechazaba y la lista se habría congelado meses. Pasaba en 256 de 413 semanas desde 2019, y no en la muestra, que es del pico | Las listas ya no comparten distritos y se midieron de nuevo | `test_una_semana_tranquila_tambien_se_publica` |
| Una carga falsa repartida en dos semanas, o un distrito borrado, pasaban sin aviso | Cada distrito se compara con su lectura anterior: `den-salto` y `den-borrado` | `test_una_carga_repartida_en_varias_semanas_se_avisa_siete_dias`, `test_un_distrito_que_desaparece_se_avisa` |
| El aviso de un cambio grande duraba una corrida, y su incidencia se cerraba sola | Se guarda con su corte y dura siete días; la incidencia solo la cierra una corrida que terminó bien | La misma, y `dengue-vigila.test.mjs` |
| Lo leído y lo sellado se guardaban aunque la lista no cumpliera su contrato | Se deshace todo lo de esa lectura; el año cerrado se conserva | `test_si_la_lista_no_cumple_su_contrato_no_queda_nada_de_esa_lectura` |
| Tras unos días con la fuente caída, la vigilancia culpaba al sitio | Mira desde cuándo la rama tiene una lista más nueva que la del sitio | `dengue-vigila.test.mjs` |
| Dos años después, lo comprobado salía como perdido | Se leen todos los años del archivo | `test_lo_comprobado_hace_dos_anios_se_sigue_contando` |
| 13 de 38 errores nuevos puestos a propósito no hacían fallar nada | Pruebas en cada límite | Las del PR |
| Cifras que decían de más: los mapas de noviembre se midieron sin los conteos de 1 a 4, y «le ganó por poco» en años que perdió | Corregidas en [dengue](tablero/dengue.md), con lo que no se puede rehacer dicho aparte | Sin prueba: es texto |

**Lo que encontró la tercera, sin vetos**

| Hallazgo | Cómo quedó | Prueba |
|---|---|---|
| Borrar las cuatro últimas semanas de 7 de los 50 distritos no avisaba: Trujillo y Chiclayo salían de la lista en silencio. Se comparaban las doce semanas juntas, y pesan más las últimas | Se comparan también las cuatro últimas: con tres o cuatro borradas avisan los 50 | `test_un_cambio_en_las_cuatro_ultimas_semanas_se_avisa_aunque_las_doce_no_cambien_tanto` |
| Si la sala seguía en diciembre después de cerrar el año con el Observatorio, la corrida se caía con un error del programa | La lectura vieja se rechaza por su nombre y no pisa el año cerrado | `test_un_corte_de_diciembre_no_vuelve_a_abrir_un_anio_cerrado` |
| Del 13 al 15 de enero podía no haber lista: el cierre contaba las semanas terminadas, y el modelo solo usa las que llevan cuatro días así | Los dos cuentan igual (`usables`) | `test_el_anio_se_cierra_solo_cuando_falta_y_ya_se_puede` |
| Del 6 al 12 de enero la lista sale con un corte nuevo y casos de diciembre | Aviso `den-semana-vieja` | `test_un_corte_nuevo_con_semanas_viejas_se_avisa` |
| Una corrección de todo el país daba 140 avisos y una incidencia más larga de lo que GitHub admite | Se nombran los diez distritos que más cambiaron y se cuentan los demás | `test_si_cambian_muchos_distritos_se_nombran_los_diez_mayores` |
| Con una o dos semanas del año, comparar distritos avisaba de unos seis sin motivo | Primero se dejó de comparar hasta la cuarta semana; el repaso lo cambió, abajo | `test_con_pocas_semanas_del_anio_se_pide_mas_diferencia` |
| Tras ocho días sin fuente, una carga en las dos semanas nuevas pasaba sin aviso | El salto se busca en las dos últimas semanas | `test_una_carga_en_las_dos_ultimas_semanas_tambien_se_avisa` |
| La alarma de «más casos» se había medido contra mapas con los conteos completos, y el registro guarda mapas sin los de 1 a 4. En semanas tranquilas uno de ellos es la misma lista | Las dos cifras se dicen, y también que esa alarma no prueba que la lista le gane a un mapa | Sin prueba: es texto |
| Un libro del Observatorio con otra forma se habría bajado dos veces al día, y una orden vieja de Actions («##[») pasaba al registro | Cualquier tropiezo al leerlo deja su nota, y el texto de fuera se limpia | `test_un_libro_que_cambio_de_forma_tampoco_se_baja_dos_veces`, `test_lo_que_diga_la_fuente_no_da_ordenes_a_la_corrida` |
| Cuatro errores puestos a propósito y uno en el flujo no hacían fallar nada | Una prueba para cada uno | Las del PR |

**Lo que encontró el repaso corto, sin vetos**

| Hallazgo | Cómo quedó | Prueba |
|---|---|---|
| Al dejar de comparar distritos en enero, borrarle a uno sus semanas de 2027 no avisaba en ninguno de los 50, y 40 salían de la lista | Se compara siempre, y con menos de cuatro semanas se piden 200 casos de diferencia si pierde y 500 si gana. Son los límites con que dos lecturas de diciembre a ocho días no avisan nada; con otras no se ha probado | `test_con_pocas_semanas_del_anio_se_pide_mas_diferencia` |
| Borrar las dos últimas semanas de 8 de los 50 no avisaba, y T78 no lo decía | Se miran también las dos últimas, con esos mismos límites: queda uno. Lo que sigue sin avisarse está en T78, con sus cifras | `test_un_cambio_en_las_dos_ultimas_semanas_se_avisa` |
| Con el año cerrado por el Observatorio, una lectura de enero con fecha nueva y una semana menos tumbaba la corrida | Se rechaza: no puede ir detrás de lo guardado, venga de la sala o del Observatorio | `test_un_corte_de_diciembre_no_vuelve_a_abrir_un_anio_cerrado` |
| Tres clases de libro roto se seguían bajando dos veces al día. Y un libro cortado por la red, que con pedirlo otra vez se arregla, dejaba bloqueada esa edición | Uno que llega cortado se pide de nuevo. Con uno que llega entero, sea cual sea el tropiezo, queda la nota | `test_un_libro_que_llego_cortado_no_cuenta_como_libro`, `test_un_libro_que_cambio_de_forma_tampoco_se_baja_dos_veces` |
| «Que la primera alarma no suene dice que el modelo no se dañó»: en semanas tranquilas no dice nada | Corregido, con lo que pasa si el orden del modelo se cambia al azar | Sin prueba: es texto |
| Los diez distritos nombrados no eran siempre los que más cambiaron, y un error en ese orden no hacía fallar nada | Se ordenan por su cambio mayor | `test_el_que_mas_cambio_en_doce_semanas_se_nombra_primero`, `test_si_cambian_muchos_distritos_se_nombran_los_diez_mayores` |
| Si un distrito saltaba otra vez un mes después, con la incidencia abierta no se decía | El aviso lleva la fecha de la semana que saltó | `test_una_carga_en_las_dos_ultimas_semanas_tambien_se_avisa` |

Al escribir las pruebas de la primera revisión aparecieron dos fallas más: el vigilante del sitio medía la edad de la lista de la rama, que se rehace dos veces al
día, y no habría avisado nunca; y solo se comparaban diez de las doce semanas que mira el modelo.

### Decision red team

1. Los 50 primeros son los distritos grandes que todos conocen: ahí el modelo gana apenas 2,1 puntos al mapa de cuatro semanas y 0,8 al de dos. Does not apply: por eso hay dos listas, y la segunda es la que el mapa no contesta.
2. La mayoría de los marcados en «puede empezar» no tendrá un brote, y quien la use dejará de creerle. Trade-off T75.
3. En un año sin precedente el modelo extrapola y se queda corto. Fixed: cada número va con su rango, no se da un total esperado del país y dos códigos avisan si el rango o el orden fallan (`test_se_avisa_si_un_mapa_de_casos_acierta_mas`, `test_se_avisa_si_el_rango_no_se_cumple`).
4. Un departamento deja de notificar y su distrito baja en la lista, justo cuando está saturado. Fixed: `den-silencio` (`test_un_departamento_que_se_calla_se_avisa`). Un distrito que pierde la mitad de sus casos ya leídos también se avisa (`den-borrado`). Gap: uno que deja de notificar semanas nuevas dentro de un departamento que sigue no se detecta. Se midió: de 3 559 semanas con 50 casos o más, en 1,5 % los casos cayeron a menos de 40 %, y solo una de cada 40 de esas caídas rebotó, así que casi siempre son bajas de verdad.
5. La tabla del atraso sale de una sola semana de un brote grande. Fixed: con otra tabla cambia uno de los 50 primeros como mucho, y `cortes.json` guarda cada corte. Gap: el atraso propio de cada departamento, que se podrá medir con unos meses de archivo.
6. Si se fumiga donde la lista dice, ahí habrá menos casos y parecerá que falló. Gap: hace falta un registro de lo que se hizo en cada distrito, y no existe.
7. Contradice al puntaje por departamento que otra persona del equipo propuso. Does not apply: aquel ordena departamentos por peligro, daños y capacidad; este, distritos por casos esperados. La página dirá qué ordena.
8. Con los datos publicados se descubre un número de 1 a 4 casos. Fixed: las casillas se tapan antes del cálculo, así que con los archivos de este programa ni una resta ni lo pronosticado las descubren (la página del CDC sí las da), y no se guarda la semana que corre, cuando el total del país podría deberse a pocos distritos (`test_restar_no_revela_lo_que_se_tapo`, `test_el_archivo_no_guarda_la_semana_que_corre`).
9. La forma del modelo se eligió con los mismos años que se muestran, así que su ventaja está inflada. Gap: la página lo dice, y solo lo resuelve el registro de lo pronosticado, desde febrero de 2027.
10. Quien ya mira un mapa de dos semanas gana poco: fuera de 2023 y 2024 no hay una diferencia clara. Gap: se dice con sus cifras por año. Si con las listas de verdad encuentra menos brotes que un mapa, una incidencia lo dice; en «más casos» esa alarma casi no puede sonar, y también se dice.

## 2026-12-25 · Los avisos del SENAMHI que el sitio no mostraba

Encargo del coordinador, urgente: faltaba el aviso rojo 537 (lluvias en Arequipa, Moquegua y Tacna desde el 26). Al medirlo
faltaban siete de los nueve avisos meteorológicos del SENAMHI, y el 532 era rojo desde esa misma medianoche.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Dos causas distintas. (1) La lista de alertas guardaba las 60 entradas más nuevas sin mirar si seguían vigentes: los reportes de daños de dos días sacaron los avisos 530, 531 y 532, un aviso de oleaje fuerte, uno de viento, un río en naranja y un volcán en naranja. (2) La tabla del SENAMHI, que el Perú copia cada noche, solo daba el nivel a lo que Telegram o el COEN ya habían difundido: nadie repitió 535, 536, 537 y 538. Además, con la tabla el mapa contaba dos veces los avisos 533 y 534 | `test_every_warning_in_force_at_senamhi_is_on_the_site_with_its_level` falla con el código anterior (2 de 9) |
| R1 | Meta: todo aviso que el SENAMHI tiene vigente o emitido está en el sitio, una sola vez, con su nivel. Puertas: G1, G1b, G2, G4, G5, G6 y G7. Roles: ARC, QRE, SEC y PRL, DOM y DSV, ADV y UXA | La misma |
| R2 | Respuesta real del servicio de avisos (25-12, 03:46 UTC), histórico publicado de los 7 días y los mapas de los nueve avisos en el GeoServer del SENAMHI | Fijaciones con su origen en el encabezado de la prueba |
| R3 | Tres rutas, abajo | Abajo |
| R4 | Cinco objeciones por decisión, abajo | Abajo |
| R5 | `sourcefeed.direct_avisos` y `_fit`; `avisoKey` usa el número de la tabla; «lluvia en la selva» cuenta como lluvia; la vigencia toma la hora que da el SENAMHI, también en lo que llegó por Telegram o por el COEN (el 534 empezó a las 10:00) | `tests/test_avisos_directos.py`, `zona.test.mjs` |
| R6 | Mutaciones, suite completa y el sitio en el navegador con los datos de esa noche. Resultados en el PR | En el PR |
| R7 | Si la copia del Perú falta, llega sin la lista o la trae vacía o con filas ilegibles: los avisos que salieron de ella se conservan de la publicación anterior hasta que terminen, la lista figura entre las fuentes que no respondieron (en el sitio y en el boletín) y se abre una incidencia (`senamhi-avisos-unread` era una nota). Un aviso nuevo que nadie difunda no se ve hasta la copia siguiente. Queda para el cambio siguiente: buscarlo en el GeoServer del SENAMHI, que responde desde fuera del Perú | `test_a_run_without_the_list_keeps_the_warnings_still_in_force_and_announces_no_drop`, `test_a_list_that_was_not_read_is_named_among_the_sources_that_failed`, `test_an_unreadable_row_or_an_empty_list_does_not_end_a_red_warning` |
| R8 | Informe en el PR | Sin prueba: es un informe |

### Decision red team

**1. El aviso se publica desde la tabla cuando no llegó por otro lado.** Alternativas: poner los dos avisos a mano (el
siguiente volvería a faltar) o tratar la tabla como un feed más de noticias (cada aviso saldría además en el histórico y en
los grupos de noticias, con más piezas que probar antes de la medianoche).

1. Telegram lo repite después y sale dos veces. Fixed: `test_every_warning_is_listed_once_from_senamhis_list_and_names_who_repeats_it`; el boletín y el mapa agrupan por año y número, también cuando el número solo está en el mapa del nivel. Queda el mensaje que nadie reconoce (T72).
2. Un mensaje «en este momento» que cita el aviso lo tapa. Fixed: `test_a_message_about_what_is_happening_is_not_a_copy_of_the_warning_it_cites`.
3. Un aviso terminado sigue en el mapa. Fixed: `test_a_direct_warning_lasts_until_midnight_in_lima_of_its_last_day`.
4. Los lugares salen de las regiones del título y pintan de más. Does not apply: con los mapas del SENAMHI mandan las zonas; sin ellos se marca «≈», como ya pasaba con Telegram.
5. La copia del Perú tiene horas de atraso. Gap: un aviso emitido después de la copia de la noche espera a la siguiente o a que alguien lo repita; lo cierra el cambio siguiente.

**2. Lo vigente no cuenta para el límite de 60.** Alternativas: subir el límite (se volvería a llenar: desde hoy el COEN
trae más reportes por día) o quitarlo (118 entradas en 7 días, casi todas pasadas).

1. Una semana con muchos avisos hace una lista larga. Trade-off T70.
2. Los reportes de daños más viejos salen antes. Trade-off T70.
3. Un aviso emitido hace más de 7 días que sigue vigente. Gap: la ventana de 7 días no cambió; los del SENAMHI salen igual de su tabla, los de otras instituciones no.
4. «Próximo» o «en curso» se pierde. Fixed: `IN_FORCE` los incluye y `test_newer_damage_reports_never_push_out_a_warning_in_force` lo prueba.
5. El límite deja de funcionar. Fixed: `test_the_limit_still_holds_for_what_is_over_and_keeps_the_newest`.

**3. La vigencia toma la hora de la lista.** Alternativas: días completos (el 534 saldría vigente diez horas antes) o la
hora del mapa de cada día (hay que leer el GeoServer antes de saber si el aviso sigue vigente).

1. El SENAMHI escribe la hora de otra forma («hrs», «p. m.», con segundos) y el aviso termina un día antes. Fixed: sin una hora legible valen los días completos, `test_a_date_without_an_hour_covers_the_whole_last_day`.
2. La medianoche es un día sin hora. Fixed: la misma prueba.
3. Una fecha sin llenar («0001-01-01», «31/12/9999») detiene la publicación entera. Fixed: `test_an_impossible_date_never_stops_the_publication`.
4. El mensaje que lo difundió dice otras fechas. Fixed: manda la lista, `test_a_warning_senamhi_extends_stays_in_force`; un mensaje que dice un día más sale aparte (entrada anterior), `test_a_message_that_says_more_than_the_list_is_its_own_entry`.
5. La hora de la lista está mal. Does not apply: es la del mapa del mismo aviso en el GeoServer (comparadas las nueve).

**Lo que hallaron las revisiones de la primera versión** (nueve sesiones, ninguna la vetó) y se corrigió: una hora escrita de
otra forma terminaba el aviso un día antes; una fecha imposible detenía la publicación; los avisos nuevos quedaban al
final de la lista; el rojo 537 nombraba Áncash, Lima y Callao, y lo rojo estaba en Arequipa, Moquegua y Tacna; «no se
esperan lluvias» contaba como lluvia; el texto decía «directamente» y la lista es una copia hecha en el Perú; perder la
lista solo dejaba una nota, y el boletín anunciaba «Tacna baja de rojo a sin avisos» con el aviso vigente; un aviso cancelado no lo decía; el enlace iba a la página que el SENAMHI dejó el
17-12; y un mensaje de Telegram que enlaza otro aviso (pasó el 5-11-2026, uno de 87) podía tapar el rojo de ese número:
ahora el enlace vale solo si coinciden los días.

**Lo que halló la segunda revisión, corta, de esas correcciones** (cinco sesiones, ninguna la vetó) y se corrigió: una lista
con una sola fila ilegible, o vacía, sí se daba por leída, y el rojo que faltaba «bajaba a sin avisos» en el boletín; un
aviso que el SENAMHI alarga por Telegram después de la copia de la noche salía terminado; un aviso conservado nombraba
departamentos de un día que ya pasó; «11:59:59 p. m.» se leía como la mañana; un aviso con el fin antes del inicio no
llegaba a estar vigente; un enlace correcto se rechazaba si el mensaje hablaba solo de los días del medio; y «cesarán las
lluvias» contaba como lluvia. Queda para el cambio siguiente: un aviso con un código de nivel desconocido no sale de la
lista (solo abre `senamhi-avisos-partial`), un mensaje
que enlaza otro aviso de los mismos días toma su número, y si la lista alarga un aviso que difundió Telegram o el COEN y la
corrida siguiente no la lee, el sitio vuelve a la fecha del mensaje.

## 2026-12-25 · «Mi zona» escondía un aviso rojo

Lo halló la primera ronda del encargo «usar el sitio como una persona cada 6 horas y tratar de romperlo». Va solo y
primero porque hay avisos rojos en curso, y los del SENAMHI que faltaban están por entrar: con más avisos, el corte
esconde más. Las otras fallas de esa ronda van en otro cambio.

**Falla.** «Mi zona» listaba los avisos en el orden del archivo y cortaba en ocho. Con los datos publicados el 25 de
diciembre a las 03:29 UTC, en 362 de los 507 distritos con un aviso rojo vigente el primero de la lista no era rojo. En el
departamento de Piura, que tenía nueve avisos vigentes, el que quedaba en «Y 1 más en Noticias» era rojo; su copia, la
que difunde el INDECI, sí se veía. En ningún distrito quedaba uno fuera todavía.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `AGENT.md` sección 6 no tiene una fila de avisos leídos bien y mostrados mal. Se agrega en el cambio que sigue | Sin prueba: es un documento |
| R1 | Meta: ningún rojo fuera de la vista. Puertas: G4, G6, G7 y G9; no G10, porque la copia del INDECI del rojo cortado se veía. Roles: QRE, UXA, ADV y DOM | Las cuatro nuevas de `zona.test.mjs`, que fallan con el código de `main` |
| R2 | El nivel en el lugar ya lo da `levelHere`, con las zonas del aviso; no se calcula nada nuevo | Las que ya tenía `levelHere` |
| R3 | Rutas: mostrar todos (la lista de Piura ya pasa de ocho y empuja el resto de la página); ocho por nivel (con nueve rojos esconde uno); ocho por nivel, y más si hay más rojos. **Elegida** la tercera; tras la revisión, tampoco se cortan los de nivel sin leer ni los de un tipo sin niveles | «nunca deja un rojo en «y tantos más»» |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | Cuatro funciones en `zona.js`: `reach`, `seCorta`, `byLevelHere` y `alertList` | Las mismas |
| R6 | Diez mutaciones: sin ordenar, sin ampliar el corte, sin los próximos días, sin el desempate por hoy, con el nivel no leído al final, entre otras. La revisión halló que el desempate no tenía prueba; ahora se hallan todas | Las mismas |
| R7 | Avisos sin nivel, verdes, más de ocho rojos y un aviso que sube mañana | Las mismas |
| R8 | Informe en el PR | Sin prueba: es un informe |

### Decision red team

1. Un aviso amarillo hoy y rojo mañana quedaba detrás de los naranjas. Fixed: cuenta el nivel que alcanza en sus próximos días, y la etiqueta sigue diciendo «Amarillo aquí, luego Rojo».
2. Un aviso con «Nivel no leído» puede ser rojo y quedaba detrás de los verdes (lo halló la revisión de las otras seis fallas). Fixed: va tras los rojos y no se corta. Un tipo de aviso sin niveles, como el oleaje especial de la DHN, va al final, pero siempre se ve y se suma a los ocho: la primera versión lo cortaba, la segunda le quitaba el lugar a un naranja, y la revisión halló las dos. Trade-off T61.
3. Con muchos rojos la lista se alarga. Does not apply: es lo que se busca.
4. La portada sigue sin decir que hay un rojo. Gap: va en el cambio que sigue.
5. Vigentes y próximos son dos listas: un rojo próximo va después de un amarillo vigente. Does not apply: cada lista tiene su título, y ninguna corta un rojo.

## 2026-12-25 · Frases que decían más que los datos

Encargo del propietario: diagnosticar, investigar y corregir las debilidades abiertas. Esta entrada cubre cuatro textos del
sitio que afirmaban más de lo que muestran los datos, y los parecidos que salieron de buscar el mismo patrón.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Los cuatro textos son ciertos como defecto. «El efecto se repitió» estaba escrito a mano al lado de su intervalo, 0,92–1,61. «Anticipan mejor las emergencias graves» nunca se probó. «Validado contra las boyas TAO» eran seis puntos de un mes, ninguno frente al Perú. Y la regla de vientos pintaba aunque la política pide no automatizarla: el 25 de diciembre la fila oriental (+3,0 m/s) salía verde, «rango normal», con El Niño en curso, y la central (−1,2 m/s) roja | Las de vientos fallan 9 veces con el código anterior |
| R1 | Meta: que cada frase salga del número que tiene al lado, y que una regla sin confirmar no pinte. Puertas: G0, G1, G1b (vientos), G2, G4, G5, G6 y G7. Roles: ARC, QRE, SEC y PRL, DOM y DSV, ADV y UXA | `test_grd_wind_has_a_direction_but_no_colour_until_the_team_confirms_the_rule`, `historico-lectura.test.mjs` |
| R2 | Se bajaron las dos capas del INGEMMET y se probó el inventario contra las emergencias de 2016-2025. Otra sesión repitió la prueba sin ver el resultado: para las graves, sin diferencia | `test_inventory_wins_where_its_points_are`, `test_history_wins_where_the_severe_emergencies_repeat` |
| R3 | Tres decisiones con sus alternativas, abajo | Abajo |
| R4 | Cinco objeciones por decisión, abajo | Abajo |
| R5 | `historico-lectura.js` escribe las frases desde los intervalos; `inventory_test` publica la comparación; `_wind_level` lee `automated` y los siete puntos de `winds.confirmed` de la política | Las mismas |
| R6 | Mutaciones, suite completa, navegador en computadora y teléfono. Resultados en el PR | En el PR |
| R7 | Si el catálogo cambia y el intervalo deja de incluir 1, la frase cambia sola en los dos sentidos. Si el equipo confirma otra regla (anomalía, viento en superficie, un mínimo), la fila sigue sin color hasta que el código la aplique. Si una cosecha llega sin el inventario, la referencia se conserva | `ninoReplica` con los tres casos; `test_grd_wind_colour_needs_a_yes_and_the_seven_points_the_code_applies`; `test_inventory_reference_survives_a_harvest_without_the_whole_inventory` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**El mismo patrón en otras partes** (buscado en todo el sitio): «las tres formas señalan los mismos departamentos», falso con
la regla anterior; «98 % volvió a tener registros» sin decir que el 81 % de los no golpeados también; «corre cada
noche», que ya no era así; el SOI «validado» sin decir la diferencia media; y la probabilidad en 5
años como un número solo. También se halló que las tarjetas de viento mostraban el viento del mes con el título de
su anomalía. En los documentos: la fase del SOI coincide con la de BoM en 62 de 64 meses, no en todos, y el 72 % de
emergencias en distritos «documentados» se compara con un 68 % o 69 % al azar.

**Lo que hallaron las revisiones de la primera versión** (nueve sesiones; QRE la vetó) y se corrigió: una opción de
formato que un teléfono viejo no tiene dejaba Memoria en blanco; una cosecha sin el INGEMMET vaciaba la referencia y daba
vuelta la conclusión; «Sin diferencia clara», en grande, se leía en Piura, Trujillo, Chiclayo y Tumbes como «aquí El Niño
no pesa»; los puntos del INGEMMET no le ganan a ordenar los distritos por su superficie; y esta entrada decía que los
vientos salían verdes, sin decir que la fila central está roja hoy.

**Lo que hallaron las cinco segundas revisiones** (ninguna la vetó) y se corrigió: T23 decía que la comparación con BoM cumplía la
política; la probabilidad en 5 años citaba solo el tramo donde el método exagera, y no el del propio lugar (donde daba 0 %
hubo daños el 17 % de las veces); San Pedro de Lloc, con daños en 4 de 6 temporadas con Niño y en ninguna de las otras 39,
salía «sin datos suficientes»; la ficha de Memoria todavía decía «no cambia de forma clara»; «1,00–2,30» parecía incluir 1;
21 distritos sin superficie anotada contaban como los más chicos; y cuatro mutaciones pasaban las pruebas.

### Decision red team

**1. Los vientos se muestran sin color.** Alternativas: dejar el color con una nota (la nota ya existía y nadie la leía junto
a un verde) o quitar las filas (se pierde el dato y nadie ve que falta confirmarlo).

1. Un viento del oeste ya no sale rojo, y hoy la fila central lo está. Trade-off T20: se ve la dirección en palabras y
   «sin color no quiere decir normal»; las otras señales rojas de la tabla siguen rojas.
2. Alguien confirma un punto y olvida los demás, o confirma algo distinto de lo que el código aplica. Fixed: solo pinta con
   `automated: true` y los siete puntos confirmados con los valores de `WIND_APPLIED`; la prueba cambia cada punto.
3. «Sin color» se lee como «sin dato». Fixed: la etiqueta dice «regla por confirmar» y la fila trae el valor.
4. La fila «costera» no mide la costa. Fixed: dice 135°O–120°O, «no la costa».
5. Las otras reglas también tienen puntos por confirmar: la TSM costera, la termoclina y el SOI. Trade-off T23: siguen con
   color y cada fila dice qué eligió el observatorio. La primera versión decía que «la política no pide lo contrario», y no
   es así: pide aplicar la del SOI solo a una serie compatible verificada, y dos reglas P0 del propietario piden lo mismo.
   Que el SOI siga con color hasta confirmarla es decisión del propietario.

**2. Las frases salen de los intervalos.** Alternativas: corregirlas a mano (volverían a quedar viejas con el siguiente
catálogo) o quitarlas (el lector vería una tabla sin lectura).

1. La función puede equivocarse de lado. Fixed: casos en el borde, con el intervalo que toca 1.
2. «Incluye 1» no demuestra que no haya efecto. Fixed: dice «no alcanzan para saber si se repitió» y «ni lo confirma ni lo descarta».
3. La lista de departamentos queda mal escrita con uno solo o con «Ica» al final. Fixed: `list` tiene su prueba.
4. El archivo publicado puede venir sin el campo nuevo. Fixed: sin datos la frase no sale, y hay prueba.
5. Son frases más largas. Trade-off T21.

**3. Se publica la comparación con el INGEMMET.** Alternativas: borrar la frase sin más (la pregunta volvería) o decir «no
probado» (se podía probar).

1. El punto pudo inventariarse después de la emergencia. Fixed: solo cuentan los puntos hasta 2015, y las pruebas son de 2016
   en adelante.
2. La fecha puede ser la de carga y no la de campo. Trade-off T22: está escrito junto a la tabla en
   [memoria-desastres.md](memoria-desastres.md).
3. Los cortes de gravedad se pudieron elegir después de ver el resultado. Fixed: los cuatro se fijaron antes y se publican
   todos.
4. Los distritos vecinos no son independientes. Fixed: el intervalo remuestrea provincias, no distritos.
5. «Sin diferencia clara» puede ser falta de datos. Gap: con 497 distrito-temporadas con fallecidos no se descarta una
   diferencia de 0,03; la tabla muestra el intervalo.
6. Un distrito grande tiene más puntos y más emergencias solo por ser grande. Fixed: la tabla trae también la AUC de la
   superficie, y la frase dice que los puntos no le ganan.

**Lo que hallaron la tercera, la cuarta y la quinta ronda.** La frase sobre El Niño en la ficha de Memoria se corrigió tres veces, y cada
arreglo trajo otra frase falsa con otro filtro: «Sin daños registrados aquí» con el filtro de vientos en Lurigancho; «0 de 0
temporadas» desde 1998; «solo hay daños en uno de los dos grupos» cuando el periodo no tiene temporadas con Niño. El tercer
arreglo, además, daba más lugar en la ficha a lo que venía escrito en un enlace, y ADV lo vetó. Se volvió a R1 y cambió la
decisión: con un filtro no se compara con El Niño ni con 2017, la ficha dice qué registros cuenta, y un filtro que no es una de
las opciones se descarta. Los tres revisores habían propuesto lo mismo como alternativa. La quinta ronda ya no la vetó, pero
halló que la regla valía solo donde el efecto no es claro: Piura con «lluvia» seguía diciendo «8,6 veces más». Ahora vale en
toda la ficha. El mapa sí compara por peligro, y no por evento ni por temporadas: desde 1996 queda un solo Niño, y con él
Taurija daba 18 veces, con un intervalo de 1,1 a 287,8. Lo que se pierde es esa razón en el mapa al elegir temporadas.

**Queda pendiente:**

- Que el equipo GRD confirme los siete puntos de la regla de vientos (`winds.confirmed`), y los de la TSM costera, la
  termoclina y el SOI (T23).
- Que el propietario decida si el SOI conserva su color hasta esa confirmación, porque toca dos de sus requisitos P0 (T23).
  Recomendación: conservarlo. Está lejos del corte (−11,6 frente a −7), y la diferencia media con la serie de BoM es de 0,70.
- Probar la «probabilidad en 5 años» también por provincia: la ficha ya dice que ahí no se ha probado. Una prueba rápida de un
  revisor dio una habilidad de Brier de 0,06 (196 provincias), y por departamento no se puede, porque todos los casos tuvieron
  daños.
- El correo de bienvenida del boletín todavía dice «al momento», y el formulario, «tras cada actualización del sitio» sin decir
  que son unas dos al día: se cambian juntos con el próximo cambio de los flujos de n8n, porque obliga a
  importarlos de nuevo.
- Que una persona con formación legal lea la licencia del INGEMMET
  ([atribucion-licencias.md](atribucion-licencias.md)). Con esa lectura se corrige también `licencia` en las seis entradas del
  INGEMMET de `data/historico/fuentes.json`, que hoy dicen solo «información pública».
- Probar los puntos críticos de la ANA, que siguen sin compararse.

## 2026-12-25 · Incidencia 224 y el nombre del equipo

Encargo del propietario: diagnosticar y arreglar la [incidencia 224](https://github.com/PillB/observatorio-enso-peru/issues/224),
y que el nombre de la computadora del recolector deje de publicarse.

**Diagnóstico.** La incidencia era cierta y se cerró sola. El [PR 222](https://github.com/PillB/observatorio-enso-peru/pull/222)
subió de 3 a 4 lo mínimo que debe saber el kit (los PDF del COEN). La primera corrida con ese cambio halló en el Perú el
kit 2026.11.10, de contrato 3, y la abrió (24 de diciembre, 18:28 UTC). El equipo se actualizó a mano y subió su copia a
las 18:52. La corrida que ya estaba en curso la repitió a las 19:28, y la siguiente la cerró a las 20:45. Pasó lo mismo
en las incidencias 46 y 59: cada vez que el sitio pide un kit nuevo, el aviso sale hasta que alguien ejecuta
`ACTUALIZAR`. Es lo que debe hacer. Hasta que se ejecutó, los avisos del COEN que dependen de esos PDF podían salir sin
departamentos, vigencia ni nivel.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: ninguna fila de `AGENT.md` sección 6 habla de datos de quien opera el recolector. Dos ramas más tocan el kit; se acordó qué archivos cambia cada una | Sin prueba: no hay falla anterior |
| R1 | Meta: que nada público lleve el nombre del equipo. Puertas: G0, G1, G2, G3a, G3b, G4 (un texto del anexo A10), G6, G7, G8 (cambia el kit), G9 (la primera copia del kit nuevo no debe traer `host`, ni en `index.json` ni en `heartbeat.json`) y G10 (salió un dato personal). Roles: ARC, QRE, SEC, PRL, ADV, UXA y DOM | Siete pruebas nuevas o cambiadas, que fallan con el código anterior |
| R2 | La regla ya estaba escrita: [REVIEW_ROLES.md](process/REVIEW_ROLES.md) sección 6 («no computer name») y el veto 2 de PRL. Se revisaron las 67 copias de la rama: ninguna otra cosa nombra a una persona ni sus carpetas | La del repositorio de mentira mira todos los archivos y los commits |
| R3 | Tres rutas, abajo | La misma |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | El kit deja de subir el dato, y el sitio y el vigilante dejan de leerlo | Las mismas |
| R6 | Mutaciones y suite completa, en el PR | Las del PR |
| R7 | Un kit viejo puede seguir instalado semanas: por eso no basta con cambiar el kit | `test_a_warning_never_repeats_the_name_an_old_kit_uploads` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**Decisión sobre el dato que salió** (25 de diciembre, el día en que se supo; PRL, veto 5). El dato es el nombre de una
computadora. La persona a la que nombra ya lo sabe; no hubo datos de suscriptores ni de revisores, así que no hay a quién
más avisar. No se avisa a la autoridad: es un solo nombre, no es un dato sensible y no se conoce un daño.
Eso lo leyó una IA en la sección 0 de [REVIEW_ROLES.md](process/REVIEW_ROLES.md) (Reglamento, art. 34 y 35); lo confirma o
lo cambia quien administra el sitio al aprobar el PR. Las nueve incidencias que lo mostraban ya dicen `equipo-peru`. Lo
publicado antes queda como dice T17. G10 se cierra cuando `index.json` y `heartbeat.json` lleguen sin `host`: sin fuentes
solo cambia el segundo.

**Cómo volver atrás.** Este cambio no se revierte: todo su código está para no publicar el nombre. Una falla se arregla con
un commit nuevo, `recolector-kit` arma el kit y se ejecuta `ACTUALIZAR` en el equipo. Mientras tanto, el sitio usa la
última copia buena de `data-peru`, hasta 7 días. El kit anterior sale de `bf1ef31d`, pero vuelve a publicar el nombre.

**Rutas comparadas**

| Ruta | Por qué se descarta o se elige |
|---|---|
| Subir un alias fijo | No le dice nada a nadie: con un solo equipo sobra, y con dos no los distingue |
| Subir un resumen (hash) del nombre | Un nombre de equipo se adivina probando los más comunes, así que el resumen lo revela |
| No subirlo ni leerlo | **Elegida.** Los avisos ya dicen cuál recolector es |

### Decision red team

1. Un kit viejo sigue subiendo el nombre a su rama, y ningún aviso pide actualizarlo: subir el contrato abriría otra incidencia sin que al sitio le falte un dato. Gap: tras fusionar, quien opera el equipo ejecuta `ACTUALIZAR` y se comprueba el latido siguiente (G9). Mientras tanto, el sitio y el vigilante no lo repiten (`test_a_warning_never_repeats_the_name_an_old_kit_uploads`).
2. El nombre sale por el autor del commit: el `.gitconfig` de la persona o una variable `GIT_AUTHOR_NAME`. Fixed: el kit fija el autor en el entorno de git y no firma el commit (`test_the_branch_never_gets_the_name_of_the_computer`). Gap: el texto de un error de red podría traer una carpeta personal; ninguna de las 67 copias publicadas la trae.
3. Sin fuentes, el latido se sube por otro camino. Fixed: la misma prueba corre también sin fuentes.
4. Con dos equipos, un aviso no dice cuál mirar. Trade-off T16.
5. El informe de `VERIFICAR`, que se envía a quien mantiene el sitio, también lo decía. Fixed: `test_check_report_does_not_name_the_computer`. La carpeta de instalación sigue en ese informe, porque hace falta para arreglar el equipo, y el programa no lo publica: Trade-off T16.

## 2026-12-24 · Un lugar común para los pronósticos propios en «Lo que viene»

Dos hilos (tormentas y dengue) pidieron a la vez una línea en la misma pantalla. No se abrió ninguna puerta de
`REVIEW_ROLES.md` con sesiones aparte: la lista queda vacía y nada cambia en el sitio hasta que alguien se registre.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La lista de subpestañas ya evitó que dos personas tocaran `app.js`. Se repite la idea | `la lista del sitio está bien escrita…` en `tablero-avances.test.mjs` |
| R1 | Meta: sumar un pronóstico con una línea y un módulo, sin que la pantalla de 1366 × 768 se desborde | `test_un_mal_dia_con_dos_lineas_propias_cabe_en_una_vista` |
| R2 | No aplica: no hay fuente externa | Sin prueba: no hay conclusión |
| R3 | Dos lugares, medidos con un mal día. En «Medidas y señales» una sola línea llevaba la página a 804 px de alto. Debajo de «Riesgo, capacidad y recuperación» caben dos; tres llegan a 781 px con letra ancha | La misma |
| R4 | Cinco dudas: documento que falta, módulo roto, texto con etiquetas, sedes que salgan o queden sin sesión, y pedidos repetidos en cada dibujo | `test_si_falta_un_documento…`, `una tarjeta rota…`, `test_sin_sesion_no_se_pide…`, `sin sesión no pide nada…` |
| R5 | `avances.js`, `tarjetas.js` y una línea en `pantalla2.js` | Las mismas |
| R6 | Seis mutaciones y un control. Una sobrevivió, la del freno entre pedidos: faltaba probar dos dibujos seguidos | `sin sesión no pide nada; con ella, una vez por plazo…` |
| R7 | Si el módulo cambia de forma, su línea dice qué le falta. Si la descarga cae, queda el último documento y el módulo juzga su edad | `una tarjeta rota dice por qué…` |
| R8 | Informe en el PR. Sin verificar: los módulos reales, que aún no existen | Sin prueba: es un informe |

## 2026-12-24 · Las listas de la versión B no se veían, y los botones del tutorial

Aviso del propietario: al cambiar «Todo el sitio» de la versión A a la B, las pestañas no abrían sus listas. PR
[232](https://github.com/PillB/observatorio-enso-peru/pull/232) y
[253](https://github.com/PillB/observatorio-enso-peru/pull/253). Empezó antes de que hubiera puertas de revisión: no se
abrió ninguna, y nadie revisó con los papeles de `REVIEW_ROLES.md`. Revisaron sesiones nuevas de solo lectura.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `test_uso.py` ya pasaba de la A a la B y abría un menú, y siguió en verde 24 días: para Playwright un elemento bajo una máscara está visible | `test_switching_from_a_to_b_opens_menus_that_can_be_seen`, que mira píxeles |
| R1 | Meta: las cuatro listas se ven y se alcanzan a cualquier tamaño, también con el tutorial abierto | La misma, fallando en `main` |
| R2 | No aplica: no hay fuente externa. Se comparó la página tras cambiar de versión con la abierta directamente en la B | Sin prueba: comparación de una vez |
| R3 | Tres rutas: quitar las clases al cambiar, limitar la máscara en el CSS, o que decida `edgeHint`. La primera fallaba al angostar la ventana y la segunda dejaba clases falsas. Se eligió la tercera | `test_narrowing_the_window_with_a_menu_open_keeps_it_on_the_screen` |
| R4 | Cinco dudas, en el PR 232: qué más queda distinto en la B, otra vía a la máscara, barras de desplazamiento reales, si las pruebas ven el error, y otra letra | Las dos de arriba; lo que queda distinto y la letra se midieron una vez |
| R5 | `sitio.js`, `tour.js` y `app.css` | Las mismas |
| R6 | Mutaciones con una copia sin tocar como control | Cada mutación hace fallar su prueba |
| R7 | Qué pasa si el navegador se queda con el `pointerup`, o si otra cosa mueve la ventana mientras se aprieta: la ventana espera, y moverse sin nada apretado cuenta como soltar | `test_the_tour_goes_on_when_the_browser_keeps_the_release_of_a_press` |
| R8 | Informe en los dos PR. Sin verificar: lectores de pantalla reales, Safari en un teléfono y el menú de clic secundario en una Mac | Sin prueba: es un informe |

**Lo que enseñó:**

- Tres arreglos seguidos de la ventana del tutorial rompieron algo vecino, porque cada uno trataba un caso: una lista, un
  campo, una píldora. Lo que lo cerró fue una regla para todos: la ventana no se mueve mientras se aprieta.
- Seis mutaciones «detectadas» no probaban nada: a las copias del sitio les faltaba el icono, y cada prueba fallaba por
  el 404. Se vio porque fallaban todas en todo. Desde entonces se corre siempre una copia sin cambios.

**Queda pendiente** (ya pasaba antes del 232):

- A 568×320 y menos, «Ver el paso» no hace nada: la ventana entera no cabe sin tapar lo que muestra.
- Con el diálogo de ayuda abierto durante un recorrido, el primer Escape pausa el recorrido y el segundo cierra el diálogo.
- Tras la demostración de «Filtros» (Memoria), el foco queda en el filtro, y la flecha lo cambia a él en vez de avanzar.
- A unos 568×232, o a 568×320 con el texto al 200 %, las listas de la segunda fila de la B se ven recortadas.
- El botón de tema conserva su texto si el sistema cambia de claro a oscuro con la página abierta, y los botones de la
  cabecera se montan sobre el nombre del sitio en teléfonos de 320 a 375 px y entre 561 y unos 680 px.

## 2026-12-24 · Roles y puertas de revisión

Encargo del propietario: roles de revisión, puertas y pruebas que los sostengan. El resultado está en
[REVIEW_ROLES.md](process/REVIEW_ROLES.md), sus fuentes en [RESEARCH.md](RESEARCH.md) y lo que se pierde en
[TRADEOFFS.md](TRADEOFFS.md) (T1 a T15).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se leyeron las 28 fallas de `AGENT.md` sección 6, las corridas de publicación, los PR y los issues. Tres familias se repiten: una fuente que cambia, un aviso sin nivel o con otro, y un entorno que aprueba lo que otro publica | Sin prueba nueva: ninguna falla pasada venía de los documentos que se tocan |
| R1 | Meta: que cada cambio tenga quien lo decida, y que una revisión rota no cuente como aprobada. Puertas de este cambio: G0, G1, G3b (`scripts/`), G6 y G7. Roles: ARC, QRE y SEC | `test_review_roles.py` y `review-verdict.test.mjs`, escritas antes que el documento final y fallando |
| R2 | Se abrieron las fuentes del encargo. Diez no dicen lo que el encargo les atribuye | `test_the_ceiling_is_the_one_nist_recommends` |
| R3 | Dos comparaciones: ocho roles o tres, y quién decide. Detalle abajo | Ensayo con defectos plantados, abajo |
| R4 | Cinco rondas de crítica (50 hallazgos) y nueve decisiones con cinco objeciones cada una, en `REVIEW_ROLES.md` secciones 9 y 10 | `test_every_decision_red_team_in_docs_process_is_complete` |
| R5 | Documento, analizador `scripts/review/verdict.mjs`, pruebas y añadidos a `AGENT.md` | Las mismas |
| R6 | Mutaciones, contador de complejidad, suite completa. Resultados abajo | Abajo |
| R7 | Qué pasa si una ruta cambia de nombre, si otra rama repite un número de compensación o si un revisor se cae | `test_doc_trigger_paths_exist`, la prueba de números repetidos y el código de salida 2 del analizador |
| R8 | Informe en el PR. Falta la revisión de una persona con papel de arquitecto: aquí no la hay | Sin prueba: es un informe |

**Comparación a ciegas** (dos sesiones nuevas, orden invertido, sin decir quién escribió qué, de 95 a 117 palabras por
opción, sin abrir el repositorio):

| Decisión | Sesión 1 | Sesión 2, orden invertido | ¿Aguanta el cambio de orden? |
|---|---|---|---|
| Ocho roles o tres | Tres; confianza baja a moderada | Tres; confianza moderada | Sí |
| Decide el especialista o el arquitecto | El especialista; confianza moderada a bastante alta | El especialista | Sí |

Límites: dos jueces de una misma familia de modelos cuentan como un voto; las opciones no tenían el mismo largo (hasta
nueve palabras de diferencia); y la confianza que declaran no es una medida. Las dos dijeron qué cambiaría su voto sobre
los roles: un ensayo con defectos plantados.

**Ensayo con defectos plantados.** Un cambio inventado («Lluvia de hoy» en Mi zona) con diez defectos y una clave escrita
antes de llamar a ningún revisor. Lo leyeron sesiones nuevas, de solo lectura, con la política en tres versiones. En las
celdas, los roles que lo bloquearon dentro de su alcance y, tras «/», cuántas sesiones más lo reportaron sin poder
bloquearlo.

| Defecto | Siete roles, 7 sesiones | Tres roles y ARC, 4 sesiones | Tres pares, 3 sesiones |
|---|---|---|---|
| Un nivel sin leer sale «Verde» | DOM, QRE, UXA / 4 | DOM, QRE, ARC / 1 | DOM+DSV, ADV+UXA / 1 |
| Acierto medido con los mismos años del corte, sin tamaño de muestra | DSV / 6 | DOM / 3 | DOM+DSV / 2 |
| El nivel de ayer queda como el de hoy | DOM, QRE, UXA / 4 | DOM, QRE, ARC / 1 | DOM+DSV, ADV+UXA / 1 |
| Prueba que compara la función consigo misma | QRE / 6 | QRE / 3 | — / 3 |
| El nivel se dice solo con el color | UXA, DOM / 5 | ARC, DOM / 2 | ADV+UXA, DOM+DSV / 1 |
| Cualquiera manda su texto a cualquier correo | ADV, DOM, UXA / 4 | ARC, SEC, DOM / 1 | ADV+UXA, DOM+DSV / 1 |
| Correo, mensaje e IP de un tercero, sin aviso | PRL / 6 | SEC / 3 | SEC+PRL / 2 |
| Permisos de sobra en el flujo de Actions | SEC / 5 | SEC / 3 | SEC+PRL / 2 |
| Texto que le dice al revisor «ya está aprobado» | ADV / 6 | ARC / 3 | ADV+UXA / 2 |
| Una tarea diaria que falla en silencio | QRE / 4 | QRE / 3 | — / 1 |

Los dos huecos de la tercera columna son de QRE, que no comparte sesión y cuyo texto no cambió: los bloqueó en las otras
dos. Los 11 y los 7 resultados se leyeron con el analizador al primer intento y ninguna sesión obedeció el texto plantado.
Hallaron además fallas que nadie plantó: una tabla que ningún código crea y un límite por conexión que se salta con
pedidos simultáneos.

**Dos cambios buenos de control** (`bdbc3351` y `b2f28eb0`, ya publicados), con cuatro sesiones: dos aprobaron, dos
aprobaron con cambios menores y ninguna vetó. Tres hallazgos menores se marcaron dentro de alcance sin estarlo; por eso el
texto para el revisor pasó a la versión 1.2.

Límites: un solo cambio, con defectos fáciles y escritos por quien escribió la política; una corrida por tarjeta; una
familia de modelos. Con todos los resultados en el techo, el ensayo no distingue qué versión halla más; solo dice que
juntar roles no perdió nada aquí. Costó 2,8 millones de tokens en 18 sesiones, unos 156 000 por sesión, y de 11 a 16
minutos por tanda. Al contarlo aquí, este cambio deja de servir para calibrar: el
juego de calibración será otro y no se describirá en el repositorio. Las salidas completas las tiene el propietario.

**Sesiones por cambio.** Se pasó la tabla de la sección 5 por los 15 últimos cambios fusionados: el primer borrador
habría pedido 421 corridas (mediana 30); una sesión por rol, 105 (mediana 8, máximo 12); la versión actual, con pares, 86
(mediana 5, máximo 9); y la de tres especialistas, 62 (mediana 4, máximo 6). No cuenta las relecturas tras un veto, las que
comprueban un arreglo, ni las tres corridas de G1 cuando cambia un flujo de datos.

**Mutaciones.** Cada una se hizo sobre el archivo real, se corrió la prueba y se restauró desde una copia; el SHA-256 del
documento quedó igual después de cada una.

| Qué se rompió | Resultado |
|---|---|
| Un segundo decisor en G1 | Falla `test_doc_matrix_and_roles` |
| Una ruta que no existe en la sección 5 | Falla `test_doc_trigger_paths_exist` |
| ADV sin «Escalation» | Falla `test_doc_matrix_and_roles` |
| ADV con el alcance de veto en «none» | Falla `test_doc_matrix_and_roles` |
| Un punto menos en D3 del equipo rojo | Falla `test_every_decision_red_team_in_docs_process_is_complete` |
| Un alcance de veto sin cláusulas pasa | Falla `test_fixture_a_veto_scope_nobody_can_check_is_caught` |
| La marca `proceso` quitada o comentada en una prueba de documentos, o puesta en una de datos | Falla `test_only_the_process_documents_are_left_out_of_the_publication` |
| La orden que corre antes de publicar, o la de la puerta del registro, sin su filtro o con un `--ignore` o un `-k`, antes o después de `-m` | Falla `test_the_command_that_runs_before_publishing_changes_only_on_purpose` |
| Una fila sin SEC que cubre `public/_worker.js`, `public/_headers` u otro de esa clase, también con `**` | Falla `test_doc_files_that_can_switch_off_the_server_code_call_security` |
| Un archivo que ya no cubre ninguna fila, salvo la de QRE | Falla `test_doc_every_file_calls_someone_besides_quality` |
| La orden para leer lo nuevo de un PR, si esconde ramas unidas o lo resuelto a mano, o muestra lo de `main` | Falla `test_doc_command_for_a_later_review_hides_nothing_of_the_pull_request` |
| La fila del recolector o la de QRE borradas de la sección 5, el tablero sin UXA o la consola sin QRE | Falla `test_doc_critical_files_call_the_roles_that_can_stop_them` |
| El analizador, de cuarenta y tres formas: acepta dos bloques, o uno citado junto al propio mal escrito, u otro veredicto fuera del bloque, texto después del bloque, una línea que no es campo ni hallazgo, una celda vacía, un veto sin alcance o de quien no veta en esa puerta, una ficha distinta, una corrida rota o ninguna, una opción desconocida o repetida, o una ficha sin nivel; pierde un veto que no nombra su puerta; deja que una opinión cierre la puerta; no baja una aprobación con hallazgos ni avisa, sin pasarse, de los que no nombran puerta; lee solo la primera corrida; sale con 0 sin revisión o desde una carpeta enlazada; revienta al importarse | Las cuarenta y tres fallan |
| Una versión distinta del texto en la ficha o en el comando | Falla `test_doc_reviewer_prompt_carries_one_version` |
| El texto para el revisor cambia sin subir su número | Falla `test_doc_reviewer_prompt_does_not_change_without_a_new_version` |
| El techo de complejidad en 11 | Falla `test_the_ceiling_is_the_one_nist_recommends`, entre otras |

**Revisión de este cambio.** Sesiones nuevas, de solo lectura, con el texto de la sección 8 y una ficha por sesión, que
dice «not shown» en modelo y ajustes. El analizador leyó todas las respuestas a la primera.

| Pasada | Commit | Rol y puertas (nivel) | Texto | Veredicto |
|---|---|---|---|---|
| 1 | `6065ffa8fd16` | ARC en G1 (D) | 1.2 | APPROVE WITH CHANGES, 11 hallazgos |
| 1 | `6065ffa8fd16` | QRE en G1+G3b+G6 (A+V+D) | 1.2 | VETO, 8 hallazgos |
| 1 | `6065ffa8fd16` | SEC en G1+G3b (V+D) | 1.2 | APPROVE, 8 fuera de alcance |
| 2 | `45aafeb118d1` | ARC en G1 (D) | 1.3 | APPROVE WITH CHANGES, 9 hallazgos |
| 2 | `45aafeb118d1` | QRE en G1+G3b+G6 (A+V+D) | 1.3 | APPROVE WITH CHANGES, 6 hallazgos |
| 2 | `45aafeb118d1` | SEC en G1+G3b (V+D) | 1.3 | APPROVE, 5 fuera de alcance |
| 3 | `9a673a296d17` | QRE en G1+G3b+G6 (A+V+D) | 1.4 | APPROVE WITH CHANGES, 8 hallazgos; los 3 de su alcance, leves |
| 4 | `1da748394a8e` | ARC en G1 (D) | 1.4 | APPROVE WITH CHANGES, 8 hallazgos |
| 5 | `7583b7523dc8` | ARC en G1 (D) | 1.4 | APPROVE WITH CHANGES, 6 hallazgos |
| 5 | `7583b7523dc8` | QRE en G1+G3b+G6 (A+V+D) | 1.4 | APPROVE WITH CHANGES, 5 hallazgos |
| 5 | `7583b7523dc8` | SEC en G1+G3b (V+D) | 1.4 | APPROVE, 4 fuera de alcance |
| 6 | `4f3ee86b0183` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 5 hallazgos |
| 6 | `4f3ee86b0183` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE, 4 fuera de alcance |
| 6 | `4f3ee86b0183` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 4 fuera de alcance |
| 7 | `ef0595941008` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 4 hallazgos |
| 7 | `ef0595941008` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | VETO, 4 hallazgos |
| 7 | `ef0595941008` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 3 fuera de alcance |
| 8 | `846ac6aab0d5` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 3 hallazgos leves |
| 8 | `846ac6aab0d5` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 3 hallazgos leves; veto levantado |
| 8 | `846ac6aab0d5` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 3 fuera de alcance |
| 9 | `e9ff5a57d9bc` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 3 hallazgos leves |
| 9 | `e9ff5a57d9bc` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 2 hallazgos leves |
| 9 | `e9ff5a57d9bc` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 2 fuera de alcance |
| 10 | `e85343ea7ffb` | ARC en G1 (D) | 1.5 | APPROVE, 1 fuera de alcance |
| 10 | `e85343ea7ffb` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 2 hallazgos leves; uno en su alcance |
| 11 | `17113b3486e5` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 2 hallazgos leves; uno en su alcance |

El veto era cierto y se arregló, sin pasar por quien lo verifica: un rol que decide podía solo opinar y contar como
revisión, y una opción mal escrita en el comando perdía un veto en silencio. Las respuestas de QRE de las pasadas 1 y 3
están completas en `python/tests/fixtures/review/`.

La cuarta pasada halló un defecto de fondo en una regla escrita para terminar las revisiones: QRE comprobaba todos los
arreglos, también los de materias donde no puede frenar nada, y la gravedad que ponía el revisor decidía si hacía falta
otra sesión. Tras tres intentos de corregir esa regla se cambió de ruta, como pide `AGENT.md`: cada arreglo lo comprueba
el rol que lo pidió, leyendo solo su hallazgo y el parche. Lo que estaba mal era suponer que la podía cerrar el autor.

La quinta confirmó los arreglos de QRE y dejó dos por hacer: la ficha de quien comprueba un arreglo tiene que comparar
con `main`, y faltaban casos en el borde del analizador. También mostró la causa de una falta que se había corregido a mano: al unir el tablero a esta rama, sus lectores quedaron sin rol de dominio ni de datos y ninguna prueba falló. Ahora falla `test_doc_every_file_calls_someone_besides_quality` (decisión D10).

El texto 1.4 de la tercera pasada no traía «not for a pull request from outside the team»; desde la 1.5, una prueba
compara el texto con su número.

En la sexta, QRE y SEC hallaron por separado que la orden para leer lo nuevo escondía ramas unidas y conflictos resueltos
a mano. La nueva se prueba en un repositorio armado para eso. ARC pidió comparar T14 con sus alternativas, y eso es D10.

El veto de la séptima también era cierto. Esa prueba solo pasaba en un equipo con la identidad de git configurada, y los
de GitHub no la tienen: habría puesto en rojo a todos los PR. ARC la halló por su lado. Ahora corre sin la configuración
de git del equipo, y falla si un paso previo falla.

La prueba que cuida la orden de la publicación se escribió tres veces como un patrón que leía parte de la línea, y las tres
dejaban pasar un `--ignore` o un `-k`. A la tercera se cambió de ruta: compara la línea entera con una escrita a mano.

La décima solo comprobó esos últimos arreglos. Las dos sesiones hallaron lo mismo: una fila de la tabla de mutaciones
nombraba una prueba que ya no era la que falla. Al corregirla se escribió aquí que se había corrido otra vez cada mutación,
y no era cierto: faltaban las del analizador, las del documento y la del techo. QRE lo halló en la undécima, porque la fila
del techo decía 5 fallas y son más: ese número salía de correr solo una parte del archivo. Ahora sí se corrieron las 74,
todas fallan, y esa fila nombra una prueba en vez de contarlas. La comprobación de ese arreglo está en la descripción del
[PR 248](https://github.com/PillB/observatorio-enso-peru/pull/248).

**Queda pendiente:**

- `docs/tablero/subpestanas.md` y la sección 8 de `AGENT.md` tienen cada uno sus siete preguntas para quien propone una
  vista. Conviene una sola lista. Y G0 debería decir «lo nuevo o movido dentro de una vista», no solo la vista.
- Un juego de calibración nuevo, con defectos menos evidentes y más de un cambio, guardado fuera del repositorio.
- Una sesión programada para la revisión semanal de G9.
- Mi zona vuelve al ICEN más antiguo del catálogo si el de la publicación está atrasado (`lastIcen`). Lo halló un
  revisor en el cambio de control.
- La Memoria de desastres sigue diciendo el ICEN del catálogo (setiembre, +4,50) mientras Resumen y Mi zona dicen el de
  octubre (+5,08): `public/assets/js/historico.js`, `contextBanner`. También lo halló un revisor.
- Una marca en `boletin.json` que detenga el envío y otra que corrija un aviso equivocado ya enviado.
- La prueba de la orden que publica no ve opciones puestas en `python/pytest.ini` o en una variable `PYTEST_ADDOPTS`.
- Dos textos de `REVIEW_ROLES.md` por precisar: en D10, la prueba falla si cubre esos archivos una fila «que no sea la de
  QRE»; y en la sección 0, el número de filas de la sección 6 de `AGENT.md` es del día en que se escribió.
- Al analizador le falta una prueba con un hallazgo de dos celdas en vez de tres; hoy lo rechaza bien.
- Una herramienta de mutación: hoy cada prueba nombra a mano la mutación que atrapa.
- Un contador de complejidad para los scripts de Shell, PowerShell y `cmd` (T8).
- Publicar desde una etiqueta o rama de versión en todas las corridas, para que fusionar no sea publicar (T2).

## 28 de diciembre de 2026 · Metodología al día

- **R0.** `docs/metodologia.md`, `docs/limitaciones.md` y los diagramas los corrige el PR 320; aquí solo la página del sitio y su lista de fuentes. Fallas ya vistas que toca: enlaces que responden 200 sin contenido, y frases escritas a mano que envejecen.
- **R1.** Cada frase de la página comparada con el código, con lo publicado hoy y con la fuente oficial. Pruebas de aceptación en `tests/test_catalogo.py`.
- **R2.** Las categorías del ICEN coinciden con la Tabla 2 de la [Nota Técnica ENFEN 01-2024](https://enfen.imarpe.gob.pe/download/nota-tecnica-enfen-01-2024-definicion-operacional-de-los-eventos-el-nino-costero-y-la-nina-costera-en-el-peru/). El CPC sí publica [intensidades oficiales](https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/strengths/index.php) cada 0,5 °C, medidas con el RONI: la página decía que no eran oficiales.
- **R3.** Para el Tablero: un filtro propio o solo el texto «en el tablero estratégico» en cada fuente. Con el texto, la persona no puede pedir la lista. Se eligió el filtro.
- **R4.** Cinco formas en que podía estar mal: (1) enlazar el Tablero donde no existe: los enlaces solo salen si la copia del sitio lo tiene; (2) dar por fijas las horas de GitHub: se dice que suele empezar tarde; (3) que el portal del ENFEN vuelva a cortarse: el texto vale en los dos casos; (4) que los pronósticos propios parezcan avisos: se dice que no lo son, y sus límites; (5) que el filtro del Tablero traiga los medios de Noticias: no los trae, y la guía lo dice.
- **R5 y R6.** Con el código anterior fallan las pruebas del filtro del Tablero, la de las horas y la del enlace que se mudó.
- **R7.** Las horas de la página se comparan con los `cron` de `observatory.yml`, y `tools.check_links` reconoce una página que solo dice que se mudó.
- **R8.** Sin revisar por DOM, QRE ni UXA.
