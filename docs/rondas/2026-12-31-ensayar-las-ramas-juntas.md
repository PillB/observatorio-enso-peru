# Ensayar juntas las ramas abiertas

La persona a cargo repitió su mensaje sobre cómo trabajar y pidió escribirlo en `AGENT.md`, con la referencia en `CLAUDE.md`. Se comparó línea por línea:
las reglas ya estaban, el techo de complejidad y la prueba por ronda también, y `CLAUDE.md` ya enlaza `/AGENT.md`. Este cambio agrega lo único que faltó
hoy: nadie prueba las ramas abiertas entre sí. Va encima de #517, que toca las mismas secciones.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | 23 de las PR abiertas del Tablero, ensayadas juntas el 31 de diciembre de 2026 sobre `7b3a160c`: ocho chocan y nueve números están dos veces (511 con 522, 496 con 525 y 528 con 529) | `test_dos_ramas_que_se_unen_solas_con_main_chocan_entre_si` |
| R1 | Meta: saberlo antes de unir, con una orden, sin mover ninguna rama. Papeles: ARC y QRE | `test_ensayar_no_mueve_ninguna_rama_ni_toca_los_archivos` |
| R2 | [`git merge-tree --write-tree`](https://git-scm.com/docs/git-merge-tree): une sin tocar el árbol ni el índice, sale con 0 o 1, y con otro número si no pudo | `test_un_git_que_no_sabe_ensayar_se_dice` |
| R3 | Rutas, abajo | Abajo |
| R4 | Cinco fallas posibles, abajo | Abajo |
| R5 | `tools/ensayo_union.py`, la regla en la sección 11 y una fila en la sección 6 de `AGENT.md`. En la 3, tres reglas que salieron de #524: la suite sana antes de romper nada, el reloj que se mueve y un solo revisor para la página y su prueba | `test_agent_md_states_the_rules_it_is_required_to_state` |
| R6 | Doce errores puestos a mano en la herramienta, uno por vez. La primera vez dos no se vieron, y tienen ahora su prueba: la fila que `main` corrige después y el número propio de una rama montada. El techo de complejidad rechazó `repetidos` (14), y se partió en tres. En las 14 PR de PillB que se unen sin choque se corrieron las pruebas de JavaScript del Tablero: 1205 pasan. La CI encontró lo que aquí no se vio: la herramienta nueva no tenía papel de revisión. La prueba lista los archivos con `git ls-files`, y se había corrido antes de agregarla a git. Ya tiene su fila, y `AGENT.md` pide agregar el archivo antes de la última corrida | `test_un_numero_repetido_se_dice_y_uno_que_ya_estaba_en_main_no` |
| R7 | Una rama que no se bajó, un git anterior a 2.38, un nombre con tilde y una rama montada sobre otra | `test_una_rama_que_no_existe_no_pasa_por_una_que_se_une`, `test_una_rama_montada_sobre_otra_no_repite_sus_numeros` |
| R8 | Falta: no corre sola en GitHub. La mitad de JavaScript del techo de complejidad la mide la CI de esta PR; aquí no cambió ningún archivo de JavaScript | Sin prueba: es informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Repartir los números a mano en el canal | Es lo que se hace hoy, y tres pares se repitieron el mismo día |
| Un trabajo de GitHub en cada PR | Con 26 abiertas, cada commit volvería a medir todas, y una PR saldría en rojo por el cambio de otra |
| **Una orden que se corre antes de tomar un número, repartir o unir** | Elegida: tarda medio minuto con 23 ramas y no culpa a nadie en la CI. Depende de que alguien la corra |

1. Un choque deja marcas en los archivos y hace chocar a las que siguen. Fixed: la rama que choca no se une (`test_dos_ramas_que_se_unen_solas_con_main_chocan_entre_si`).
2. Una rama montada sobre otra parecería repetir sus números. Fixed: `test_una_rama_montada_sobre_otra_no_repite_sus_numeros`.
3. Sin bajar las PR, diría que nada choca. Fixed: sale con 2 y nombra la rama (`test_una_rama_que_no_existe_no_pasa_por_una_que_se_une`).
4. «Une» se leería como «funciona». Fixed: el informe termina con «No se corrió ninguna prueba» y la regla pide correrlas sobre la unión.
5. Nadie la corre. Trade-off T940.

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T940 | 2026-12-31 | El ensayo es una orden y no un trabajo de GitHub | Si nadie la corre, el choque se ve al unir, como hoy | Una PR no debe salir en rojo por lo que hizo otra | Si vuelve a repetirse un número después de esta fecha |
