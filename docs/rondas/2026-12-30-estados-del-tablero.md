# 2026-12-30 · Las máquinas de estado del Tablero

**Pedido.** Encontrar las máquinas de estado implícitas de la aplicación, dibujarlas y explicarlas, y buscar estados errados, choques, contradicciones y estados
que no sirven, con su causa. [maquinas-de-estado.md](../maquinas-de-estado.md) ya tenía las del sitio público; faltaban las del Tablero, sus cuentas y los reportes.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyó el documento, el código del Tablero, las consolas y el servidor, y los PR que tocan lo mismo (#508, #509, #511, #514, #515) | Sin prueba: es lectura del código |
| R1 | Metas: cada máquina con su diagrama; ningún botón sin efecto; ningún aviso que ya no sea cierto; «Sesión cerrada» solo si es verdad | `test_lo_que_se_ve_es_de_quien_dice_ser_y_salir_cierra_esa_sesion` |
| R2 | Quién lo sufre: el televisor tras un corte, dos personas en una computadora, quien imprime y quien pliega el mapa | `test_volver_a_intentar_se_dice_solo_mientras_sea_cierto`, `test_con_el_mapa_plegado_un_numero_abre_su_lista` |
| R3 | Otras rutas: una biblioteca de estados, o arreglar cada caso donde nace. Ver el equipo rojo de abajo | Sin prueba: es la comparación que decide |
| R4 | Equipo rojo: se sospechó que quitar un número lo dejaba nombrado en el mapa y que un día vencido dejaba vacío «Lo que viene». Se probaron y ninguna era cierta: no se tocó nada | Sin prueba nueva: no había defecto |
| R5 | Los arreglos E27 a E34. E36 lo corrigió el #514 y E35 el #578 | `test_tablero_estados.py`: 12 casos fallan con el código de antes |
| R6 | Lo parecido: el cierre con otra cuenta estaba igual en las consolas de carga y de lugares. Una prueba esperaba «Sesión cerrada» con la de otra persona abierta: ahora pide que se diga | `si en el navegador ya entró otra cuenta, no se dice «cerrada» a secas: esa sigue abierta` |
| R7 | Recorrido de cada control en siete pantallas, 24 recorridos al azar de 200 pasos y quince páginas del sitio publicado | `test_en_el_mapa_de_tormentas_cada_boton_hace_algo_o_se_ve_apagado`, que salió de ahí |
| R7b | La CI falló una vez en el contraste de una hora (4,46 de 4,5). No era el color: la herramienta medía la cinta de avisos mientras corría, y en un equipo lento la foto salía unos píxeles después. Ahora la detiene para medir; quedó el arreglo que otra rama llevó antes a `main` | `test_la_cinta_no_corre_entre_anotar_las_letras_y_la_foto_y_despues_sigue` |
| R7c | Con Atrás la página volvía siempre arriba (E37). Se usa lo que el sitio ya tenía. No se repone lo elegido en mapas ni filtros: cada pantalla guarda lo suyo, y apretarlo otra vez lo cambiaba | `test_atras_y_adelante_vuelven_a_donde_se_estaba` y los tres que le siguen |
| R8 | Diez máquinas nuevas (24 a 33) con sus diagramas, y las filas E27 a E37 | Sin prueba: es documentación |

## Equipo rojo: qué hacer si en otra pestaña entró otra cuenta

**Elegida: la consulta dice de quién es lo que muestra; si es otra, se borra todo y se sigue con la de ahora.**

1. La página podría quedar pidiendo sin fin. Does not apply: se pregunta quién hay una vez, y otra a los 5 minutos si nadie contesta.
2. Lo interno de la primera podría verse con la segunda. Fixed: se borra de la memoria antes de preguntar.
3. Un servidor de antes no conocería la cabecera. Does not apply: ya la comprueba en todas las rutas con sesión.
4. Quien miraba ve un instante de «sesión vencida». Trade-off T987: dura lo que tarda una respuesta, y seguir mostrando lo anterior sería mezclar cuentas.
5. Lo que la primera persona había elegido en el mapa se pierde. Trade-off T988: solo si cambia la cuenta; la misma persona sigue donde estaba.

**Descartada: bloquear la página y pedir que se ingrese otra vez.**

1. Un televisor se queda sin datos hasta que alguien lo toque. Gap: es justo lo que `regreso.js` evita.
2. La persona que acaba de entrar tendría que hacerlo dos veces. Gap.
3. Con dos pestañas de la misma cuenta podría bloquear sin razón. Fixed: compara el usuario.
4. El aviso no diría qué hacer con la sesión abierta. Gap.
5. Protege igual lo interno. Does not apply: no gana nada frente a la elegida.

**Descartada: una biblioteca de estados para todo el Tablero.**

1. Cambia todos los archivos que cinco PR abiertos están cambiando. Gap.
2. Los estados errados nacen de dos verdades para lo mismo, y una biblioteca no las junta sola. Gap.
3. Agrega peso y una dependencia a un sitio que no tiene ninguna. Gap.
4. Daría diagramas que no se desactualizan. Gap de la elegida: el documento se mantiene a mano.
5. Se puede hacer después, máquina por máquina. Does not apply ahora.

**Trade-offs.** T987: un instante sin datos al cambiar de cuenta. T988: al cambiar de cuenta se pierde lo elegido en el mapa.
