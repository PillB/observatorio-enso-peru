# 2026-12-28 · Cortes de luz en «Afuera», la cinta y el detalle

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 a R5 | El equipo pidió sumar la electricidad. Con los datos del 28 de diciembre, 2 de 8 cortes del día no tenían hora de retorno. Objeción: una de cada cuatro fallas nunca la recibe, y el rojo quedaría encendido un mes. El color dura 24 horas, y sin hora de retorno las horas solas no dan rojo (T134) | `test_tablero_luz.py`, `tablero-luz.test.mjs` |
| R6 | En la revisión se propuso que un corte sin hora de retorno y con menos de 50 000 usuarios no pase de naranja ni entre en la cinta. De 147 sin esa hora el 27 a las 21:20, ninguno la había recibido el 28 a las 13:36. Se aceptó | `test_las_horas_dan_rojo_solo_con_un_retorno_previsto_que_no_llega` |
| R3, unión con #293 y #337 | Con trece temas, un día real con letra ancha deja ocho filas completas en vez de nueve: la menos grave pasa a la línea de abajo, con su nivel. OSINERGMIN entra en la lista de fuentes de Metodología | `test_un_dia_real_cabe_en_una_vista_sin_texto_cortado`, `test_catalogo.py` |
| R3, lectura directa | Con el flujo de n8n apagado el tema saldría atrasado casi siempre. El robot le pide los cortes a OSINERGMIN en cada corrida; la tabla del flujo queda de respaldo. El texto libre de la empresa no se copia. Propuesto y escrito en la revisión | `test_tablero_luz_directo.py` |
| R8 | No se sabe si OSINERGMIN responde desde las máquinas de GitHub. Si no, entra el respaldo, y el reporte de la corrida dice el motivo | `test_primero_la_fuente_y_si_falla_el_archivo_del_flujo` |
| R9 | La revisión automática del PR dejó seis hallazgos, todos ciertos. Uno de más de 24 horas con retorno por llegar desaparecía; «sin hora de retorno» y «Volvió» decían más de lo que se sabe; la copia pasaba por una lectura de hoy; una provincia desconocida rompía la lista; y un corte en varios departamentos llenaba la cinta | `test_uno_de_hace_mas_de_un_dia_sigue_mientras_su_retorno_previsto_no_llegue`, `test_una_copia_se_dice_en_las_cuentas_y_en_las_dos_fichas_y_sigue_listando`, `tablero-luz.test.mjs` |
| R3, unión con #366 | Electricidad es un número más de «Servicios esenciales», con su lista por departamento y su capa. No suma en «Dónde coinciden». Sin nada leído no se nombra (T332); si OSINERGMIN no respondió, sí. En la misma unión, los dos textos de Agua de la revisión de #373 y «parte de total» en todas las cifras | `tablero-cinco-temas.test.mjs`, `tablero-cortes.test.mjs`, `tablero-indicadores.test.mjs` |

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T134 | 2026-12-28 | Un corte de luz imprevisto y sin hora de retorno lleva color solo 24 horas. Con una hora que no ha llegado, lo lleva hasta que llegue; va en rojo si afecta a 50 000 usuarios o más, o si pasa de 8 horas con un retorno previsto que no llega | Un apagón real de más de un día y sin hora de retorno pierde el color y queda listado hasta las 72 horas. Uno largo y sin hora de retorno se queda en naranja, fuera de la cinta | OSINERGMIN no confirma cuáles siguen: 116 de 485 fallas en 30 días nunca recibieron su hora de retorno | Si OSINERGMIN publica el estado de cada corte, o el equipo elige otros límites |
