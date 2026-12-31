# «Alimentos» y todo el Tablero, cada 15 minutos

Pedido de la persona a cargo del 31 de diciembre: que cada indicador se renueve por lo menos cada 15 minutos, con el nombre genérico en los pedidos o desde el Perú si hace falta; comparar las rutas antes
de elegir, simular las fallas que vienen y decir cada costo. Guía: `docs/tablero/alimentos-periodos.md`, «Cómo se renueva».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Nada de «Alimentos» se renovaba solo, y el resto del Tablero, cada 75 a 90 minutos. Causa: dos programas que nadie corría, un BCRP copiado a mano y un reloj con una hora y cuarto de espera | `test_todos_los_indicadores_salen_de_una_fuente_que_se_revisa` |
| R1 | A los 15 minutos la página abierta trae lo nuevo y conserva lo elegido | `test_a_los_15_minutos_entra_lo_nuevo_sin_tocar_lo_que_la_persona_eligio` |
| R2 | Las cinco fuentes, con el nombre genérico, responden desde la nube. El BCRP sí: rechazaba al nombre de la biblioteca. Su servicio da lo mismo que lo copiado a mano, serie por serie | `test_el_servicio_del_bcrp_da_lo_mismo_que_se_habia_copiado_a_mano` |
| R3 | Cinco rutas comparadas, en la guía. Queda preguntar poco y leer entero solo si cambió | `test_en_un_dia_se_pregunta_96_veces_y_se_lee_entera_una_si_no_cambio` |
| R4 | Revisión en contra, abajo | `test_si_una_fuente_cambia_solo_ella_falla_y_todo_sigue_con_lo_ultimo_bueno` |
| R5 | Reglas sin red (`alimentos_refresco.py`), pedidos aparte, una rama de datos y una función que la sirve | `test_la_primera_vez_crea_la_rama_y_despues_cada_revision_tiene_su_padre` |
| R6 | Un día entero del reloj contra un GitHub que tarda 3, 5 y 10 minutos: ningún documento espera más de 15 al siguiente | `tablero-respaldo.test.mjs` |
| R7 | En el navegador, con lo nuevo, sin respuesta, con una fuente que falla y a 390 px | `test_tablero_alimentos_renueva.py` |
| R8 | Falta instalar el reloj a mano y el lector del cuadro del último mes, que prepara la otra parte del equipo. La página lo dice | `test_dice_que_fuente_falla_desde_cuando_y_que_sigue_lo_ultimo` |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Que «cada 15 minutos» se lea como que el precio cambia cada 15 minutos | Fixed: la nota dice cada cuánto publica cada fuente y hasta qué día llega |
| Que una fuente caída diga «revisado hace 5 min» | Fixed: esa hora solo avanza si la fuente respondió |
| Que una página contra robots con un 200 pase por dato vacío | Fixed: se reconoce y no se rodea |
| Que el BCRP cambie el orden de sus series o la base del índice | Fixed: se reconocen por su nombre, y un valor fuera de lo creíble detiene la lectura |
| Que una lectura cortada borre alimentos | Fixed: con menos de 80 % de lo que había se retiene |
| Que algo que ya falló se baje entero 96 veces al día | Fixed: insiste cada 2 horas si la fuente no cambió |
| Que la renovación traiga algo más viejo que lo que se ve | Fixed: lo encontró la prueba del sitio que deja de responder |
| Que un error nuestro se anote como falla de la fuente | Fixed: detiene la corrida |
| Que el documento externo, cuatro veces más seguido, llene la base | Fixed: se guardan enteras 12 horas y no 2 días |
| Que un mercado que todavía no reporta se lea como que no llegó nada | Fixed: el 30 de diciembre arroz, aceite, azúcar, fideos, huevos y leche salían con 0 toneladas y −100 % en «Hoy», y el arroz de la semana con un día de menos. Ahora cada uno va hasta el último día de su mercado |
| Que la cola de GitHub se llene | Trade-off T1072 |

## Trade-offs

| ID | Decisión | Alternativa | Costo |
|---|---|---|---|
| T1070 | Pregunta corta cada 15 minutos y lectura entera solo si cambió o una vez al día | Leer todo siempre | Una corrección que no mueve la fecha de la fuente se ve al día siguiente |
| T1071 | Un commit por revisión en `data-alimentos`, aunque no haya nada nuevo | Guardar solo si cambió | Unos 96 commits de 2 kB al día. Sin ellos no se sabría si nadie revisó o si no hubo nada nuevo |
| T1072 | Todo el Tablero cada 15 minutos, no solo «Alimentos» | Un reloj aparte | Cuatro veces más pedidos a cada fuente, sin dato más nuevo en las que publican una vez al día. Usa las máquinas de GitHub: con la cola llena, una lectura puede esperar más de 15 minutos |
| T1073 | El documento externo se guarda entero 12 horas | 2 días | Para mirar qué decía el Tablero ayer a las 15:00 solo queda el corte de las 07:00 |
| T1074 | Las cifras de los PDF del MIDAGRI se siguen escribiendo a mano; el robot avisa que hay otra edición | Leer el PDF | Hasta que alguien la escriba, sigue la anterior con su fecha. Leer mal un cuadro dibujado daría una cifra falsa |

T908 (las series del BCRP copiadas a mano) ya no rige: se leen de su servicio de datos.
