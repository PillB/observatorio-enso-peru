# 2026-12-29 · El robot ya no pide al CDC lo que ya tiene

**Pedido.** Seguir leyendo las salas públicas del CDC, hospitalizados por dengue incluidos, con buenas prácticas y sin afectar su servicio.

**Causa.** La sala diaria cambia una vez por día hábil. El robot corre unas 27 veces al día y en cada una abría dos sesiones completas, de dengue y
de leptospirosis, aunque la página dijera el mismo corte. Las salas semanales sí se leían una vez por edición, pero su página se miraba en cada corrida.

| Ronda | Qué se hizo | Prueba |
|---|---|---|
| R1 | Con el mismo corte no se abre la sesión; a las 6 horas se relee, por si una tabla se corrigió sin cambiar la fecha | `test_la_sala_diaria_se_lee_una_vez_por_corte_y_cada_seis_horas` |
| R2 | Las páginas semanales se miran cada 3 horas, salvo que a la edición le falte una parte | `test_la_sala_se_consulta_una_vez_por_edicion_y_si_calla_sigue_con_su_fecha` |
| R3 | Medio segundo de descanso antes de cada consulta de una sesión | `test_descansa_antes_de_cada_consulta_y_no_mas` |
| R4 | Contra el CDC, dos corridas a una hora de distancia | La primera, 14 envíos entre las dos enfermedades; la segunda, ninguno: solo las dos páginas, con las mismas cifras |

**Descartado.** Espaciar también la página de los boletines: es una sola por corrida, y la corrida aparte del PDF comparte esa memoria y habría dejado de
avisar una falla.

**Queda.** Si una tabla nueva no se entiende, se vuelve a pedir en cada corrida hasta que cuadre, como antes. La lista por distrito sigue con dos lecturas al día.
