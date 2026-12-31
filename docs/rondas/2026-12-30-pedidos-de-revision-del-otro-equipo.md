# Quién responde cuando el otro equipo pide una revisión

La persona a cargo repitió su mensaje sobre cómo trabajar y agregó algo nuevo: quién revisa cuando el otro equipo lo pide. Se comparó línea por línea con
`AGENT.md`, que ya tenía lo demás.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Hoy hubo dos listas para la misma PR, y la rama cambió mientras se escribía una revisión | `test_agent_md_states_the_rules_it_is_required_to_state` |
| R1 | Agregar solo lo que falta. Papeles: ARC | La misma |
| R2 | Fuentes: el mensaje, `AGENT.md`, `REVIEW_ROLES.md` y las reglas del canal (#234) | Sin prueba: es lectura |
| R3 | 1: ponerlo en `REVIEW_ROLES.md`, que trata de revisores independientes y no de quién contesta. 2: en las reglas del canal, que no están en `main`. Elegida 3: junto a los papeles, en la sección 10 de `AGENT.md` | `test_every_path_agent_md_cites_exists` |
| R4 | Que nombre a una persona y caduque: dice «the owner's account». Que frene las líneas de aviso: quedan fuera de la aprobación. Que dos sesiones respondan: se busca antes y se toma en el canal | `test_agent_md_states_the_rules_it_is_required_to_state` |
| R5 | Seis reglas, una fila en la sección 6 y la fecha en que se repitió el pedido | La misma |
| R6 | Quitar cualquiera de las cuatro frases hace fallar la prueba | La misma |
| R7 | Si el canal cambia de número, la regla nombra uno que ya no sirve: está en un solo lugar | Sin prueba: depende de GitHub |
| R8 | Costo: 20 líneas más en un archivo que ya es largo | Sin prueba: es informe |

La fila de la sección 6 viene de `docs/rondas/2026-12-30-alimentos-datos-firmes.md`, que todavía no está en `main` (#516).
