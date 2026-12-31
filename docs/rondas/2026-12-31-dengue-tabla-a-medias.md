# 2026-12-31 · Una tabla del CDC sin un departamento no baja el total del país

**Pedido.** Que un hueco en la sala diaria del CDC no se publique como si hubiera menos dengue. Sale de la revisión independiente del PR 539, y va aparte porque vale
para cualquier versión de la tarjeta.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | En la sala diaria del 28 de diciembre se quitó Lima, a propósito. El Tablero pasaba de 207 064 casos a 172 412, decía que el dengue bajaba 8 % y no avisaba. La fuente no ha fallado así todavía: es una simulación | `test_el_total_del_pais_no_baja_en_el_documento` |
| R1 | Meta: con un departamento de menos, sigue el corte anterior con su fecha, y el aviso dice cuál falta | `test_una_tabla_sin_un_departamento_que_tenia_casos_no_se_usa` |
| R2 | Causa: la tabla omite al departamento sin casos, así que uno que falta por error se ve igual y queda en cero | Sin prueba: es la causa, y la prueba de R1 la repite |
| R3 | Otras rutas, en la revisión de abajo | Sin prueba: es la comparación que decide |
| R4 | Se compara con la última lectura guardada del mismo año | `test_al_que_tenia_pocos_casos_o_en_un_anio_nuevo_si_se_le_cree` |
| R5 | Vuelve sola cuando el departamento vuelve | `test_cuando_el_departamento_vuelve_la_tabla_se_usa_y_el_aviso_se_va` |
| R6 | Daños a propósito, con una copia sana de control: sin la regla, sin mirar el año, y con el límite en 19 y en 21. Cada uno hace fallar una prueba | Las de R1 y R4 |
| R7 | Se corrió la prueba nueva sobre `main` y sobre el PR 518 sin la regla: falla en los dos, así que el hueco ya existe en ambos | `test_el_total_del_pais_no_baja_en_el_documento` |
| R8 | Lo que no se resuelve aquí, en Queda y en los Gap de abajo | Sin prueba: es lo que falta |

## Decision red team

La decisión: rechazar la tabla entera si no trae a un departamento que ya tenía 20 casos o más en el año.

Otras rutas:

- Exigir los 25 departamentos: Moquegua o Tacna pueden pasar el año sin casos, y la sala entera se perdería.
- Poner en su lugar lo que traía ese departamento: mezcla dos cortes en un total con una sola fecha.
- Mirar solo si baja el total del país: Tumbes entero no lo mueve casi nada, y no diría cuál falta.

Cómo podría estar mal:

1. El CDC quita a un departamento a propósito. Trade-off T951.
2. El departamento viene, pero con menos casos que ayer. Gap: no se detecta aquí.
3. En la primera corrida, sin nada guardado, no hay con qué comparar. Gap: pasa solo si se pierde la memoria del robot.
4. En enero todos vuelven a empezar. Fixed: solo se compara dentro del mismo año.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T951 | No usar una tabla sin un departamento que ya tenía 20 casos o más | Si el CDC lo quita a propósito, el total se queda en el corte anterior, con aviso, hasta que la sala semanal sea más nueva | Un acumulado del año no vuelve a cero, y publicar un total sin Lima sería falso |

**Queda.** Nada de esta ronda cambia una pantalla ni toca los archivos del PR 518.
