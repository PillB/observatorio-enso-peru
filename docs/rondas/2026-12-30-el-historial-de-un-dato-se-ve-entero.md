# El historial de un dato se ve entero

30 de diciembre de 2026. «Historial» mostraba los 200 cambios más nuevos de un dato y no decía si había más. Se halló al corregir la descarga del
registro de uso (PR 472), que tenía la misma falla.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Es la segunda vez que un tope calla: se revisaron los `LIMIT` del tablero. Los ingresos de una cuenta y el registro de uso ya avisan; este era el que quedaba | Sin prueba: es una lectura del código |
| R1 | Se fijó qué se espera con 200, 201 y 401 cambios: todos, en orden, y ninguno dos veces | `tablero_api.test.mjs` |
| R2 | Quitar el tope haría crecer la respuesta sin límite; solo avisar deja sin ver lo que falta. Se eligió pedir de a 200, con un botón | Sin prueba: es la comparación que decide |
| R3 | El servidor manda además la revisión que sigue, `anterior`, para mostrar qué cambió en la última que se ve, y `sigue`, para pedir la parte siguiente | `tablero_api.test.mjs` |
| R4 | Consola: dice cuántos cambios se ven, y «Ver cambios anteriores» agrega los demás | `test_el_historial_de_mas_de_200_cambios_se_ve_entero` |
| R5 | Equipo rojo: si se corta la red, lo que se veía sigue ahí y el error se dice en el mismo cuadro. La primera versión sabía si había más contando lo que la cuenta podía ver: con cambios reservados de por medio, habría vuelto a callar los que faltaban. Ahora se cuenta sobre lo guardado, y lo reservado sigue sin salir | `test_el_historial_de_mas_de_200_cambios_se_ve_entero` y `tablero_hechos.test.mjs` |
| R6 | Mutaciones a mano: leer 200 en vez de 201, no usar `anterior` para comparar, no filtrar `anterior`, contar lo que se ve en vez de lo guardado y pedir siempre la primera parte. Cada una hace fallar una prueba | Las tres de arriba |
| R7 | Complejidad: ninguna función nueva pasa de 10 | `test_complexity.py` |
| R8 | Se corrigió la guía de la consola | `test_cada_ronda_de_docs_rondas_dice_con_que_se_probo` |

**Después de publicar.** Codex halló en la PR 477 que, si la primera parte venía vacía para la cuenta, el cuadro terminaba diciendo «0. Hay más» con
un cambio a la vista. El texto dependía de cuántos se veían; ahora depende de si se pidió otra parte. Lo prueba
`test_si_la_primera_parte_del_historial_viene_vacia_lo_dicho_se_corrige_al_seguir`.

**Lo que se cede.** Para llegar al primer cambio de un dato con miles hay que tocar el botón varias veces.
