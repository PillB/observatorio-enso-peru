# 2026-12-28 · Las reglas de los agentes: lo que ya estaba y la prueba que faltaba

El dueño pidió poner sus reglas en el archivo de agentes, con una prueba por tarea y por ronda, un `chore(lint)` con techo de
complejidad, y la referencia en `CLAUDE.md`. Casi todo estaba en `main` desde noviembre. Faltaban sus tres últimas líneas en la
cita y algo que vigilara que cada ronda nombra su prueba.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `AGENT.md`, `CLAUDE.md` y `AGENTS.md` ya existían y se remiten entre sí; el techo es 10 en Python y JavaScript, y `main` lo cumple: 687 funciones en la lista el 28, 734 al ponerla. La regla de una prueba por ronda no la vigilaba nada: el 28, 2 de las 11 entradas de `main` y 4 de las 13 de las PR abiertas la incumplían | `test_the_repository_is_within_its_baseline` |
| R1 | Meta: cita completa y regla vigilada, sin frenar las PR abiertas. Puertas G1 y G6; roles ARC, QRE y SEC | `test_cada_ronda_de_docs_rondas_dice_con_que_se_probo`, que falló con dos entradas de `main` antes de ponerle fecha de inicio |
| R2 | El límite de 10 es el de McCabe que recomienda [NIST SP 500-235](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication500-235.pdf), §2.5; las herramientas se compararon en `docs/complejidad.md`. No se cambia | `test_the_ceiling_is_the_one_nist_recommends` |
| R3 | Abajo | Abajo |
| R4 | Las cinco objeciones, abajo | `test_cada_falta_se_dice` |
| R5 | `test_rondas_registradas.py`, la cita y dos frases en `AGENT.md` | `test_una_ronda_completa_pasa` y `test_cada_falta_se_dice` |
| R6 | Se corrió contra las entradas de las PR 284, 314, 320, 337, 338, 340, 342, 343, 345, 346 y 347: con la lista de excepciones de entonces, ninguna fallaba. Mutaciones a mano en el código de la prueba, todas notadas: leer «R6 a R8» como dos pasos, no mirar la columna, no mirar si la prueba existe | `test_cada_falta_se_dice` |
| R6, revisión | Otra sesión (QRE y SEC, puertas G1 y G6) aprobó con cambios: una fila sin su casilla de prueba pasaba, igual que «pendiente» o «N/A», y nada probaba a qué entradas se aplica. Corregido | `test_una_marca_de_vacio_no_es_una_prueba` |
| R5, choques entre PR | Tres reglas en la sección 8 de `AGENT.md`, pedidas por el coordinador. Salen de repetir las 390 fusiones de la semana: 145 chocaron (medido en el hilo de la PR 320, no repetido aquí). La de los diagramas lleva una excepción, que amplió la revisión: con un feed de más, la CI falla por el conteo aunque `--check` pase. Lo que se pierde, en T243 | Sin prueba: son reglas de trabajo; las rutas y los comandos que citan los mira `test_agent_md.py` |
| R6, al unir `main` | Unas seis horas después, 12 de las 51 entradas de `main` no cumplían: una lista a mano crecía con cada fusión. Se cambió por una fecha: se revisan las del 30 de diciembre en adelante | `test_se_revisan_las_entradas_desde_el_30_de_diciembre` |
| R5, segundo mensaje | El dueño repitió el mensaje el 29. Se comparó frase por frase: faltaban su principio y su final, que ya eran reglas sin decir que las pidió, y ahora van en una tabla. «Do not ask questions just go» no se escribió: vale para esa tarea, y chocaría con preguntar a Mirloct. Se agregó, a pedido del coordinador, no quitar nada que haya pedido sin cambiar su prueba y decir por qué | `test_agent_md_states_the_rules_it_is_required_to_state` |
| R7 | Si alguien mueve la carpeta, la prueba falla en vez de pasar vacía. Si se renombra una prueba, la entrada falla solo cuando no le queda ninguna que exista | `test_cada_ronda_de_docs_rondas_dice_con_que_se_probo` |
| R8 | Informe en la PR | Sin prueba: es un informe |

## Decision red team

### D1 — Cómo vigilar que cada ronda tenga su prueba

Rutas descartadas: exigir que toda PR con código cambie un archivo de pruebas (se cumple tocando cualquiera, y frena un cambio que
solo borra código) y dejarlo a quien revisa (así estaba, y 6 de 24 entradas lo incumplían). Elegida: leer la tabla de la entrada.

1. Nombrar una prueba no dice que sea buena. Trade-off T242: lo miran la mutación y la revisión.
2. Frenaría las PR abiertas. Fixed: solo se revisan las entradas desde el 30 de diciembre (`DESDE`).
3. Una entrada vieja fallaría al renombrarse una prueba años después. Fixed: basta con que una de las que nombra exista.
4. Una ruta vieja en un documento podría frenar la publicación de un aviso. Fixed: marca `proceso`, que `observatory.yml` deja fuera.
5. Quien no escribe la entrada no falla. Gap: ninguna prueba distingue una tarea sin entrada de un arreglo menor; lo mira quien revisa.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T242 | 2026-12-28 | Una prueba automática mira la forma de cada entrada de `docs/rondas/`: pasos, columna de la prueba y que una prueba nombrada exista. Vale para las entradas desde el 30 de diciembre | No sabe si la prueba es buena ni si falta la entrada entera. Las anteriores se quedan como están, y una con la fecha atrasada se escapa: eso lo cuida la revisión | Lo que se puede comprobar sin adivinar es la forma; exigir más frenaba las PR abiertas | Si aparece una entrada que cumple la forma con una prueba que no prueba nada |
| T243 | 2026-12-28 | Un solo hilo dibuja los diagramas de arquitectura, una rama une `main` solo si hay choque o lo piden, y las filas viejas de `docs/TRADEOFFS.md` no se tocan | Los diagramas van detrás del código hasta que ese hilo los dibuje (requisito M8); una rama puede pasar sola y fallar junto a otra; y una fila vieja no avisa que otra ronda la corrigió | Cada choque repite todas las pruebas y las máquinas de GitHub son pocas. Las citas y los conteos sí se mantienen al día, porque la CI los exige, y quien fusiona prueba las PR juntas | Si los diagramas pasan a dibujarse al publicar, o si una fusión rompe `main` por no haberse probado junta |
